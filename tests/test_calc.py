"""Tests for the tank model."""

from __future__ import annotations

import pytest

from custom_components.solar_water_heater_showers.calc import water_at_shower_temp
from custom_components.solar_water_heater_showers.const import (
    ORIENTATION_HORIZONTAL,
    ORIENTATION_VERTICAL,
    ZONE_SHARES,
)

HORIZONTAL = ZONE_SHARES[ORIENTATION_HORIZONTAL]
VERTICAL = ZONE_SHARES[ORIENTATION_VERTICAL]


def test_shares_sum_to_one() -> None:
    """Each orientation covers the whole tank."""
    assert sum(HORIZONTAL) == pytest.approx(1)
    assert sum(VERTICAL) == pytest.approx(1)


def test_mixing() -> None:
    """A zone is mixed with mains water down to the shower temperature."""
    # Top zone 60 °C, 31.28 L; mains 15 °C, shower 40 °C: 31.28 * 45 / 25.
    litres = water_at_shower_temp([60, 30, 20, 10], 15, 160, 40, HORIZONTAL)
    assert litres == pytest.approx(160 * 0.1955 * 45 / 25)


def test_whole_tank_hot() -> None:
    """All zones count when all are hot enough."""
    litres = water_at_shower_temp([60, 60, 60, 60], 15, 160, 40, VERTICAL)
    assert litres == pytest.approx(160 * 45 / 25)


def test_zone_at_shower_temp_counts_as_is() -> None:
    """A zone exactly at the shower temperature needs no mixing."""
    litres = water_at_shower_temp([40, 39.9, None, None], 15, 160, 40, VERTICAL)
    assert litres == pytest.approx(40)


def test_missing_zones_are_skipped() -> None:
    """Zones without a reading count as not usable."""
    litres = water_at_shower_temp([None, 60, None, None], 15, 160, 40, VERTICAL)
    assert litres == pytest.approx(40 * 45 / 25)


def test_warm_mains() -> None:
    """If the mains is as warm as the shower, hot water counts as is."""
    litres = water_at_shower_temp([60, 60, 60, 60], 39.8, 160, 40, VERTICAL)
    assert litres == pytest.approx(160)
