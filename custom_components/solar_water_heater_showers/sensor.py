"""Sensors for the Solar Water Heater Showers Calculator."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
    UnitOfVolume,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from .calc import water_at_shower_temp
from .const import (
    CONF_CAPACITY,
    CONF_FALLBACK_MAINS,
    CONF_INLET_SENSOR,
    CONF_SHOWER_TEMP,
    CONF_SHOWER_VOLUME,
    CONF_TANK_ORIENTATION,
    CONF_ZONE_SENSORS,
    DEFAULT_ORIENTATION,
    DOMAIN,
    MAINS_WINDOW,
    ZONE_SHARES,
)

_LOGGER = logging.getLogger(__name__)

ATTR_WHOLE_SHOWERS = "whole_showers"
ATTR_MAINS_TEMPERATURE = "mains_temperature"


def _celsius(state: State | None) -> float | None:
    """Return a temperature sensor's state in °C, or None without a value."""
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
        value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
    return value


class ShowerCalculator:
    """Follow the source sensors and compute the results."""

    def __init__(self, hass: HomeAssistant, options: dict[str, Any]) -> None:
        """Initialize from the config entry's options."""
        self.hass = hass
        self.zone_sensors: list[str] = [options[key] for key in CONF_ZONE_SENSORS]
        self.inlet_sensor: str = options[CONF_INLET_SENSOR]
        self.capacity = float(options[CONF_CAPACITY])
        self.shower_temp = float(options[CONF_SHOWER_TEMP])
        self.shower_volume = float(options[CONF_SHOWER_VOLUME])
        self.fallback_mains = float(options[CONF_FALLBACK_MAINS])
        self.shares = ZONE_SHARES[
            options.get(CONF_TANK_ORIENTATION, DEFAULT_ORIENTATION)
        ]

        # Inlet readings (time, °C), oldest first. The first one may be older
        # than the window: its value still held at the start of the window.
        self._samples: deque[tuple[datetime, float]] = deque()
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._expiry_unsub: CALLBACK_TYPE | None = None

        self.mains_temp: float | None = None
        self.water_litres: float | None = None

    # ---- lifecycle ----

    async def async_start(self) -> None:
        """Load the inlet history and start following the sensors."""
        await self._async_load_history()
        self._unsubs.append(
            async_track_state_change_event(
                self.hass, [self.inlet_sensor], self._async_inlet_changed
            )
        )
        self._unsubs.append(
            async_track_state_change_event(
                self.hass, self.zone_sensors, self._async_zone_changed
            )
        )
        self._update()

    @callback
    def async_stop(self) -> None:
        """Stop following the sensors."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._expiry_unsub is not None:
            self._expiry_unsub()
            self._expiry_unsub = None

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call listener whenever the results change."""
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    async def _async_load_history(self) -> None:
        """Seed the inlet readings of the last 24 h from the recorder."""
        now = dt_util.utcnow()
        start = now - MAINS_WINDOW
        states: list[State] = []
        if "recorder" in self.hass.config.components:
            # Imported here: the recorder is optional.
            from homeassistant.components.recorder import get_instance, history

            try:
                result = await get_instance(self.hass).async_add_executor_job(
                    history.state_changes_during_period,
                    self.hass,
                    start,
                    now,
                    self.inlet_sensor,
                    True,  # no_attributes
                )
            except Exception:  # history is a nice-to-have
                _LOGGER.warning(
                    "Could not load the history of %s; the mains temperature "
                    "starts from its current value",
                    self.inlet_sensor,
                    exc_info=True,
                )
            else:
                states = result.get(self.inlet_sensor, [])
        for state in states:
            # History is loaded without attributes: use the current unit.
            value = _celsius(self._with_current_unit(state))
            if value is not None:
                self._samples.append((max(state.last_changed, start), value))
        current = self.hass.states.get(self.inlet_sensor)
        value = _celsius(current)
        if value is not None and (not self._samples or self._samples[-1][1] != value):
            self._samples.append((now, value))

    def _with_current_unit(self, state: State) -> State:
        current = self.hass.states.get(self.inlet_sensor)
        unit = current.attributes.get(ATTR_UNIT_OF_MEASUREMENT) if current else None
        if unit is None:
            return state
        return State(state.entity_id, state.state, {ATTR_UNIT_OF_MEASUREMENT: unit})

    # ---- events ----

    @callback
    def _async_inlet_changed(self, event: Event[EventStateChangedData]) -> None:
        if (value := _celsius(event.data["new_state"])) is not None:
            self._samples.append((dt_util.utcnow(), value))
        self._update()

    @callback
    def _async_zone_changed(self, event: Event[EventStateChangedData]) -> None:
        self._update()

    @callback
    def _async_window_expired(self, now: datetime) -> None:
        self._expiry_unsub = None
        self._update()

    # ---- calculation ----

    @callback
    def _update(self) -> None:
        self.mains_temp = self._mains_minimum()
        self._schedule_expiry()

        top = _celsius(self.hass.states.get(self.zone_sensors[0]))
        if top is None:
            self.water_litres = None
        else:
            zones = [top] + [
                _celsius(self.hass.states.get(entity_id))
                for entity_id in self.zone_sensors[1:]
            ]
            mains = self.fallback_mains if self.mains_temp is None else self.mains_temp
            self.water_litres = water_at_shower_temp(
                zones, mains, self.capacity, self.shower_temp, self.shares
            )

        for listener in list(self._listeners):
            listener()

    def _mains_minimum(self) -> float | None:
        """Return the lowest inlet reading over the last 24 h."""
        cutoff = dt_util.utcnow() - MAINS_WINDOW
        # Keep one reading at or before the cutoff: it held at the cutoff.
        while len(self._samples) > 1 and self._samples[1][0] <= cutoff:
            self._samples.popleft()
        if not self._samples:
            return None
        return min(value for _, value in self._samples)

    def _schedule_expiry(self) -> None:
        """Recompute when the oldest reading leaves the window."""
        if self._expiry_unsub is not None:
            self._expiry_unsub()
            self._expiry_unsub = None
        if len(self._samples) > 1:
            when = self._samples[1][0] + MAINS_WINDOW + timedelta(seconds=1)
            self._expiry_unsub = async_track_point_in_utc_time(
                self.hass, self._async_window_expired, when
            )

    @property
    def showers(self) -> float | None:
        """Return the number of showers available."""
        if self.water_litres is None:
            return None
        return self.water_litres / self.shower_volume


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    calculator = ShowerCalculator(hass, dict(entry.options))
    entry.async_on_unload(calculator.async_stop)

    device = DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        entry_type=DeviceEntryType.SERVICE,
    )
    async_add_entities(
        [
            MainsTemperatureSensor(calculator, entry, device),
            WaterAtShowerTempSensor(calculator, entry, device),
            ShowersAvailableSensor(calculator, entry, device),
        ]
    )
    await calculator.async_start()


class _CalculatorSensor(SensorEntity):
    """A sensor that shows one of the calculator's results."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _key: str

    def __init__(
        self, calculator: ShowerCalculator, entry: ConfigEntry, device: DeviceInfo
    ) -> None:
        self._calculator = calculator
        self._attr_translation_key = self._key
        self._attr_unique_id = f"{entry.entry_id}_{self._key}"
        self._attr_device_info = device

    async def async_added_to_hass(self) -> None:
        """Follow the calculator."""
        self.async_on_remove(
            self._calculator.async_add_listener(self.async_write_ha_state)
        )


class MainsTemperatureSensor(_CalculatorSensor):
    """Lowest inlet reading over the last 24 h."""

    _key = "mains_temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        """Return the mains temperature."""
        return self._calculator.mains_temp


class WaterAtShowerTempSensor(_CalculatorSensor):
    """Litres of water at shower temperature."""

    _key = "water_at_shower_temp"
    _attr_device_class = SensorDeviceClass.VOLUME_STORAGE
    _attr_native_unit_of_measurement = UnitOfVolume.LITERS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:water-thermometer"

    @property
    def available(self) -> bool:
        """Return whether the top zone sensor has a value."""
        return self._calculator.water_litres is not None

    @property
    def native_value(self) -> float | None:
        """Return the usable water."""
        if self._calculator.water_litres is None:
            return None
        return round(self._calculator.water_litres, 1)


class ShowersAvailableSensor(_CalculatorSensor):
    """Number of showers the tank is good for."""

    _key = "showers_available"
    _attr_native_unit_of_measurement = "showers"
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:shower-head"

    @property
    def available(self) -> bool:
        """Return whether the top zone sensor has a value."""
        return self._calculator.showers is not None

    @property
    def native_value(self) -> float | None:
        """Return the showers available."""
        if (showers := self._calculator.showers) is None:
            return None
        return round(showers, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return whole showers and the mains temperature used."""
        showers = self._calculator.showers
        mains = self._calculator.mains_temp
        return {
            ATTR_WHOLE_SHOWERS: math.floor(showers) if showers is not None else None,
            ATTR_MAINS_TEMPERATURE: round(mains, 1) if mains is not None else None,
        }
