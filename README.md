# Overgaz Bulgaria Integration for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Home Assistant integration for monitoring gas consumption from [Overgaz Bulgaria](https://my.overgas.bg).

## Features

- **Gas Last Month** - Consumption in the latest published month (m³)
- **Gas This Year** - Consumption in the published months of the latest year (m³)
- **Gas Meter Total** - Latest meter reading (m³)
- **Monthly history** - Long-term statistic "Overgaz gas consumption", dated to the month the gas was used

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click the three dots in the top right corner
3. Select "Custom repositories"
4. Add this repository URL and select "Integration" as the category
5. Click "Add"
6. Search for "Overgaz Bulgaria" and install it
7. Restart Home Assistant

### Manual Installation

1. Download the `custom_components/overgaz` folder from this repository
2. Copy it to your Home Assistant `config/custom_components/` directory
3. Restart Home Assistant

## Configuration

1. Go to Settings → Devices & Services
2. Click "Add Integration"
3. Search for "Overgaz Bulgaria"
4. Enter your my.overgas.bg credentials

## Sensors

| Sensor | Description | Unit |
|--------|-------------|------|
| Gas Last Month | Gas used in the latest published month | m³ |
| Gas This Year | Gas used in the published months of the latest year | m³ |
| Gas Meter Total | Latest meter reading | m³ |

## Notes

- Data is fetched once every 24 hours (Overgaz only provides monthly statistics)
- For the Energy Dashboard, use the **Overgaz gas consumption** statistic as the gas source, replacing any Overgaz sensor there. The portal publishes a month after it ends, so a sensor would put the gas in the wrong month

## License

MIT
