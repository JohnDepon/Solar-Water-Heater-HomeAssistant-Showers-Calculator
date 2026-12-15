"""The tank model: pure functions, no Home Assistant imports."""

from __future__ import annotations

from collections.abc import Sequence


def water_at_shower_temp(
    zone_temps: Sequence[float | None],
    mains_temp: float,
    capacity: float,
    shower_temp: float,
    shares: Sequence[float],
) -> float:
    """Return the litres of water at shower temperature the tank can give.

    Every zone at or above the shower temperature is mixed with mains water
    down to the shower temperature. Colder zones, and zones without a
    reading, count as not usable. If the mains water is about as warm as the
    shower, hot water counts as is.
    """
    litres = 0.0
    for temp, share in zip(zone_temps, shares, strict=True):
        if temp is None or temp < shower_temp:
            continue
        volume = capacity * share
        if shower_temp - mains_temp > 0.5:
            volume *= (temp - mains_temp) / (shower_temp - mains_temp)
        litres += volume
    return litres
