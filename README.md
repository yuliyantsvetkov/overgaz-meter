# Overgaz Bulgaria Integration for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Home Assistant integration for monitoring gas consumption from [Overgaz Bulgaria](https://my.overgas.bg).

## Features

- **Current Month Usage** - Gas consumption for the current billing period (m³)
- **Yearly Total** - Cumulative gas consumption for the current year (m³)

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
| Current Month Usage | Gas used in current billing period | m³ |
| Yearly Total | Total gas used this year | m³ |

## Notes

- Data is fetched once every 24 hours (Overgaz only provides monthly statistics)
- Sensors are compatible with Home Assistant Energy Dashboard

## License

MIT
