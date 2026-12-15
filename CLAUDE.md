# HomeAssistant Solar Water Heater Showers Calculator

Home Assistant custom integration (HACS) that estimates how many showers a solar water heater's tank is good for. Set up entirely in the UI.

## Stack

- Python custom integration with a config flow and an options flow (`schema_config_entry_flow`); all settings live in the config entry's options
- Tests: `pytest-homeassistant-custom-component`; lint: ruff

## Layout

- `custom_components/solar_water_heater_showers/`: the integration
  - `calc.py`: the tank model, pure Python
  - `sensor.py`: follows the source sensors, keeps the 24 h inlet window, creates the 3 sensors
  - `config_flow.py`, `translations/en.json`: the UI
  - `brand/`: icon served by Home Assistant and checked by HACS
- `tests/`: run with `python -m pytest`
- `hacs.json`, `.github/workflows/`: HACS, hassfest and test validation; release zip
- `README.md`: installation, settings and the calculation

## Conventions

- The model: 4 equal-height zones. Horizontal round tank shares are 0.1955 / 0.3045 / 0.3045 / 0.1955; vertical 0.25 each. Each zone at or above the shower temperature is mixed with mains water down to it. The mains temperature is the 24 h minimum of the inlet sensor, seeded from the recorder at startup.
- No YAML configuration: every setting goes through the config and options flows.
- Releases: `version` in `manifest.json` must match the release tag (`v1.0.0`).
