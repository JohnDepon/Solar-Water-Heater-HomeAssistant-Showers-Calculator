# Solar Water Heater Showers Calculator for Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Validate](https://github.com/JohnDepon/Solar-Water-Heater-HomeAssistant-Showers-Calculator/actions/workflows/validate.yml/badge.svg)](https://github.com/JohnDepon/Solar-Water-Heater-HomeAssistant-Showers-Calculator/actions/workflows/validate.yml)

A Home Assistant integration that estimates how many showers the hot water in a solar water heater's tank is good for. It uses 4 temperature sensors at different heights in the tank and the mains water temperature, which is measured, not fixed.

Everything is set up in the UI: no YAML.

The results are ordinary sensors, so you can use them in automations, notifications, history graphs and dashboards.

## What you need

- 4 temperature sensors in the tank, from top to bottom, spaced evenly
- A temperature sensor on the cold water inlet (*Water in*)
- Home Assistant 2025.1 or newer

## Installation

### HACS (Marketplace)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JohnDepon&repository=Solar-Water-Heater-HomeAssistant-Showers-Calculator&category=integration)

1. Click the button above, or in HACS open **⋮ → Custom repositories**, add `https://github.com/JohnDepon/Solar-Water-Heater-HomeAssistant-Showers-Calculator` with type **Integration**.
2. Download **Solar Water Heater Showers Calculator**.
3. Restart Home Assistant.

### Manual

Copy `custom_components/solar_water_heater_showers` into `<config>/custom_components/`, or unzip `solar_water_heater_showers.zip` from the [latest release](https://github.com/JohnDepon/Solar-Water-Heater-HomeAssistant-Showers-Calculator/releases/latest) there. Then restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=solar_water_heater_showers)

**Settings → Devices & services → Add integration → Solar Water Heater Showers Calculator**, then fill in:

| Setting | Default | Meaning |
| --- | --- | --- |
| Name | `Solar water heater` | Name of the device; the entity IDs start with it |
| Tank top / upper middle / lower middle / bottom sensor | | The 4 tank sensors, top to bottom |
| Cold water inlet sensor | | The *Water in* sensor |
| Tank orientation | Horizontal | Horizontal for a round tank lying down, vertical for a standing tank |
| Tank capacity | `160` L | Tank volume |
| Shower temperature | `40` °C | Temperature at the shower head |
| Water per shower | `40` L | Litres of mixed water one shower uses |
| Fallback mains temperature | `15` °C | Used only when the inlet sensor has no value |

To change them later, open the integration and click **Configure**. Several tanks can be added, one entry each.

Sensors in °F or K are converted.

## Entities

With the default name:

| Entity | What it is |
| --- | --- |
| `sensor.solar_water_heater_mains_temperature` | Lowest *Water in* reading in the last 24 h, in °C |
| `sensor.solar_water_heater_water_at_shower_temp` | Usable water at shower temperature, in litres |
| `sensor.solar_water_heater_showers_available` | Showers available, e.g. `4.8`, with the attributes `whole_showers` (`4`) and `mains_temperature` |

The water and showers sensors are unavailable while the top tank sensor has no value.

## How it works

### Zone volumes

Each of the 4 zones is ¼ of the tank's height. In a round tank lying horizontally, the middle zones hold more water than the top and bottom ones. Each zone's volume is the area of its circular slice:

```
A(h) = r²·acos((r−h)/r) − (r−h)·√(2rh − h²)
```

That gives shares of 19.55 %, 30.45 %, 30.45 % and 19.55 %: for a 160 L tank, 31.3 L, 48.7 L, 48.7 L and 31.3 L. A vertical tank has 25 % in each zone.

### Mains water temperature

The mains temperature changes a lot over the year, and it changes the result: the colder the mains water, the more hot water each shower needs. With 60 °C water in the tank, a 40 °C shower is about 56 % hot water when the mains is 15 °C, 62 % at 8 °C, and only 33 % at 30 °C.

The *Water in* sensor sits on the inlet pipe. It only reads the true mains temperature while water flows; between draws the pipe warms up. Every hot water draw pulls fresh mains water past it, so its **lowest reading over the last 24 hours** is a good measure of the mains temperature, and it follows the seasons.

After a restart, the last 24 hours are read back from the recorder.

### Showers

Every zone at or above the shower temperature is mixed with mains water down to the shower temperature:

```
V_mixed = V_zone × (T_zone − T_mains) / (T_shower − T_mains)
showers = Σ V_mixed / shower_volume
```

Zones below the shower temperature count as not usable, so the estimate errs on the low side. If the mains water is as warm as the shower, hot water counts as is.

## Example automation

```yaml
automation:
  - alias: "Warn when hot water is low"
    triggers:
      - trigger: numeric_state
        entity_id: sensor.solar_water_heater_showers_available
        below: 1
    actions:
      - action: notify.notify
        data:
          message: "Less than one shower of hot water left."
```

## Development

```sh
python -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/python -m pytest
```

To release: bump `version` in `manifest.json`, then publish a GitHub release tagged `v<version>`. The release workflow attaches the zip.

## License

[MIT](LICENSE)
