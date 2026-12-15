"""Tests for seeding the mains temperature from the recorder."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from homeassistant.core import HomeAssistant

from .test_init import INLET, MAINS, C, _set_tank, _setup

# The recorder must start before Home Assistant.
pytestmark = pytest.mark.usefixtures("recorder_mock", "enable_custom_integrations")


async def test_mains_seeded_from_history(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """After a restart the last 24 h of inlet history count."""
    _set_tank(hass, [60, 60, 60, 60], 9)
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(hours=2))
    hass.states.async_set(INLET, "22", C)
    await async_wait_recording_done(hass)

    await _setup(hass)
    assert float(hass.states.get(MAINS).state) == 9


async def test_old_history_is_ignored(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Readings that changed more than 24 h ago do not count."""
    _set_tank(hass, [60, 60, 60, 60], 9)
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(hours=2))
    hass.states.async_set(INLET, "22", C)
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(hours=24, minutes=1))

    await _setup(hass)
    assert float(hass.states.get(MAINS).state) == 22
