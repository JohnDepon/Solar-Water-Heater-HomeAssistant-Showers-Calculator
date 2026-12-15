"""Config flow for the Solar Water Heater Showers Calculator."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import CONF_NAME, UnitOfTemperature, UnitOfVolume
from homeassistant.helpers import selector
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaConfigFlowHandler,
    SchemaFlowFormStep,
)

from .const import (
    CONF_CAPACITY,
    CONF_FALLBACK_MAINS,
    CONF_INLET_SENSOR,
    CONF_SHOWER_TEMP,
    CONF_SHOWER_VOLUME,
    CONF_TANK_ORIENTATION,
    CONF_ZONE_SENSORS,
    DEFAULT_CAPACITY,
    DEFAULT_FALLBACK_MAINS,
    DEFAULT_NAME,
    DEFAULT_ORIENTATION,
    DEFAULT_SHOWER_TEMP,
    DEFAULT_SHOWER_VOLUME,
    DOMAIN,
    ORIENTATION_HORIZONTAL,
    ORIENTATION_VERTICAL,
)

_TEMPERATURE_SENSOR = selector.EntitySelector(
    selector.EntitySelectorConfig(
        domain="sensor", device_class=SensorDeviceClass.TEMPERATURE
    )
)


def _number(
    minimum: float, maximum: float, step: float, unit: str
) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


OPTIONS_SCHEMA = vol.Schema(
    {
        **{vol.Required(key): _TEMPERATURE_SENSOR for key in CONF_ZONE_SENSORS},
        vol.Required(CONF_INLET_SENSOR): _TEMPERATURE_SENSOR,
        vol.Required(
            CONF_TANK_ORIENTATION, default=DEFAULT_ORIENTATION
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[ORIENTATION_HORIZONTAL, ORIENTATION_VERTICAL],
                translation_key=CONF_TANK_ORIENTATION,
                mode=selector.SelectSelectorMode.LIST,
            )
        ),
        vol.Required(CONF_CAPACITY, default=DEFAULT_CAPACITY): _number(
            10, 2000, 1, UnitOfVolume.LITERS
        ),
        vol.Required(CONF_SHOWER_TEMP, default=DEFAULT_SHOWER_TEMP): _number(
            25, 60, 0.5, UnitOfTemperature.CELSIUS
        ),
        vol.Required(CONF_SHOWER_VOLUME, default=DEFAULT_SHOWER_VOLUME): _number(
            5, 500, 1, UnitOfVolume.LITERS
        ),
        vol.Required(CONF_FALLBACK_MAINS, default=DEFAULT_FALLBACK_MAINS): _number(
            0, 40, 0.5, UnitOfTemperature.CELSIUS
        ),
    }
)

CONFIG_SCHEMA = vol.Schema(
    {vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector()}
).extend(OPTIONS_SCHEMA.schema)

CONFIG_FLOW = {"user": SchemaFlowFormStep(CONFIG_SCHEMA)}
OPTIONS_FLOW = {"init": SchemaFlowFormStep(OPTIONS_SCHEMA)}


class ConfigFlowHandler(SchemaConfigFlowHandler, domain=DOMAIN):
    """Handle a config flow for the calculator."""

    config_flow = CONFIG_FLOW
    options_flow = OPTIONS_FLOW

    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Return the config entry title."""
        return cast(str, options[CONF_NAME])
