"""Tests for the config flow and the sensors."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.solar_water_heater_showers.const import (
    CONF_CAPACITY,
    CONF_FALLBACK_MAINS,
    CONF_INLET_SENSOR,
    CONF_SHOWER_TEMP,
    CONF_SHOWER_VOLUME,
    CONF_TANK_ORIENTATION,
    CONF_ZONE_SENSORS,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    CONF_NAME,
    STATE_UNAVAILABLE,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ZONES = [f"sensor.boiler_{n}" for n in range(1, 5)]
INLET = "sensor.water_in"
C = {ATTR_UNIT_OF_MEASUREMENT: UnitOfTemperature.CELSIUS}

OPTIONS = {
    **dict(zip(CONF_ZONE_SENSORS, ZONES, strict=True)),
    CONF_INLET_SENSOR: INLET,
    CONF_TANK_ORIENTATION: "horizontal",
    CONF_CAPACITY: 160,
    CONF_SHOWER_TEMP: 40,
    CONF_SHOWER_VOLUME: 40,
    CONF_FALLBACK_MAINS: 15,
}

MAINS = "sensor.solar_water_heater_mains_temperature"
WATER = "sensor.solar_water_heater_water_at_shower_temp"
SHOWERS = "sensor.solar_water_heater_showers_available"


def _set_tank(hass: HomeAssistant, temps: list[float], inlet: float) -> None:
    for entity_id, temp in zip(ZONES, temps, strict=True):
        hass.states.async_set(entity_id, str(temp), C)
    hass.states.async_set(INLET, str(inlet), C)


async def _setup(hass: HomeAssistant, options: dict | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Solar water heater",
        options={CONF_NAME: "Solar water heater", **(options or OPTIONS)},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow(hass: HomeAssistant) -> None:
    """The UI flow creates an entry with every setting."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    _set_tank(hass, [60, 50, 30, 20], 15)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "Solar water heater", **OPTIONS}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Solar water heater"
    assert result["options"][CONF_INLET_SENSOR] == INLET
    assert hass.states.get(SHOWERS) is not None


async def test_options_flow(hass: HomeAssistant) -> None:
    """Changing the settings in the UI reloads the sensors."""
    _set_tank(hass, [60, 60, 60, 60], 15)
    entry = await _setup(hass)
    assert float(hass.states.get(WATER).state) == pytest.approx(288.0)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, CONF_CAPACITY: 200}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert float(hass.states.get(WATER).state) == pytest.approx(360.0)


async def test_sensors(hass: HomeAssistant, entity_registry: er.EntityRegistry) -> None:
    """The sensors follow the tank and inlet temperatures."""
    _set_tank(hass, [60, 50, 30, 20], 15)
    entry = await _setup(hass)

    assert float(hass.states.get(MAINS).state) == 15
    # 31.28 L at 60 °C and 48.72 L at 50 °C, mixed down to 40 °C with 15 °C.
    water = 160 * 0.1955 * 45 / 25 + 160 * 0.3045 * 35 / 25
    assert float(hass.states.get(WATER).state) == pytest.approx(round(water, 1))
    showers = hass.states.get(SHOWERS)
    assert float(showers.state) == pytest.approx(round(water / 40, 1))
    assert showers.attributes["whole_showers"] == 3
    assert showers.attributes["mains_temperature"] == 15

    assert entity_registry.async_get(SHOWERS).unique_id == (
        f"{entry.entry_id}_showers_available"
    )

    # The tank cools down.
    hass.states.async_set(ZONES[0], "35", C)
    hass.states.async_set(ZONES[1], "35", C)
    await hass.async_block_till_done()
    assert float(hass.states.get(SHOWERS).state) == 0

    # No top reading: no estimate.
    hass.states.async_set(ZONES[0], "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get(SHOWERS).state == STATE_UNAVAILABLE

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_mains_is_24h_minimum(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The mains temperature is the lowest inlet reading of the last 24 h."""
    _set_tank(hass, [60, 60, 60, 60], 12)
    await _setup(hass)
    assert float(hass.states.get(MAINS).state) == 12

    freezer.tick(timedelta(hours=1))
    hass.states.async_set(INLET, "25", C)
    await hass.async_block_till_done()
    assert float(hass.states.get(MAINS).state) == 12

    # 12 °C held until 1 h after start; past 25 h it has left the window.
    freezer.tick(timedelta(hours=24, minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert float(hass.states.get(MAINS).state) == 25


async def test_fahrenheit_inlet(hass: HomeAssistant) -> None:
    """Sensors in °F are converted."""
    _set_tank(hass, [60, 60, 60, 60], 15)
    hass.states.async_set(
        INLET, "59", {ATTR_UNIT_OF_MEASUREMENT: UnitOfTemperature.FAHRENHEIT}
    )
    await _setup(hass)
    assert float(hass.states.get(MAINS).state) == pytest.approx(15)


async def test_no_inlet_uses_fallback(hass: HomeAssistant) -> None:
    """Without an inlet reading the fallback mains temperature is used."""
    for entity_id in ZONES:
        hass.states.async_set(entity_id, "60", C)
    await _setup(hass, {**OPTIONS, CONF_FALLBACK_MAINS: 10})
    assert hass.states.get(MAINS).state == "unknown"
    assert float(hass.states.get(WATER).state) == pytest.approx(160 * 50 / 30, abs=0.1)
