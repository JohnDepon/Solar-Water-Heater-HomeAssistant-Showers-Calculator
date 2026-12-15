"""Constants for the Solar Water Heater Showers Calculator."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "solar_water_heater_showers"

CONF_ZONE_SENSORS: Final = (
    "zone_top_sensor",
    "zone_upper_middle_sensor",
    "zone_lower_middle_sensor",
    "zone_bottom_sensor",
)
CONF_INLET_SENSOR: Final = "inlet_sensor"
CONF_TANK_ORIENTATION: Final = "tank_orientation"
CONF_CAPACITY: Final = "capacity"
CONF_SHOWER_TEMP: Final = "shower_temperature"
CONF_SHOWER_VOLUME: Final = "shower_volume"
CONF_FALLBACK_MAINS: Final = "fallback_mains_temperature"

ORIENTATION_HORIZONTAL: Final = "horizontal"
ORIENTATION_VERTICAL: Final = "vertical"

# Share of the tank in each of the 4 equal-height zones, top to bottom.
# A round tank lying horizontally holds more water in the middle zones.
ZONE_SHARES: Final = {
    ORIENTATION_HORIZONTAL: (0.1955, 0.3045, 0.3045, 0.1955),
    ORIENTATION_VERTICAL: (0.25, 0.25, 0.25, 0.25),
}

DEFAULT_NAME: Final = "Solar water heater"
DEFAULT_CAPACITY: Final = 160
DEFAULT_SHOWER_TEMP: Final = 40
DEFAULT_SHOWER_VOLUME: Final = 40
DEFAULT_FALLBACK_MAINS: Final = 15
DEFAULT_ORIENTATION: Final = ORIENTATION_HORIZONTAL

# The mains temperature is the lowest inlet reading over this window.
MAINS_WINDOW: Final = timedelta(hours=24)
