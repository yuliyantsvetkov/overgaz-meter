# Overgaz Bulgaria HACS Integration Design

## Overview

A Home Assistant custom integration (HACS-compatible) that fetches monthly gas consumption data from the Overgaz Bulgaria portal and exposes it as sensors.

## Sensors

| Sensor | Entity ID | Value | Attributes |
|--------|-----------|-------|------------|
| Current Month Usage | `sensor.overgaz_current_month` | `0.124` (m³) | `period_name`, `year`, `month` |
| Yearly Total | `sensor.overgaz_yearly_total` | `0.241` (m³) | `year`, `months_included` |

Both sensors use device class `gas` and state class `total` for energy dashboard compatibility.

## Authentication Flow

1. **Setup via UI** - User adds integration through Settings → Devices & Services → Add Integration
2. **Config flow** prompts for:
   - Username (email)
   - Password
3. **Login process**:
   - POST to Liferay login endpoint to get session cookies
   - Store session cookies for subsequent API calls
   - Re-authenticate automatically when session expires
4. **Credentials storage** - Stored in `.storage/core.config_entries` (encrypted by HA)

## File Structure

```
custom_components/overgaz/
├── __init__.py          # Integration setup, coordinator
├── manifest.json        # HACS/HA metadata
├── config_flow.py       # UI setup flow
├── const.py             # Constants (domain, URLs, etc.)
├── sensor.py            # Sensor entities
├── api.py               # Overgaz API client (login, fetch data)
└── strings.json         # UI translations
```

## Data Flow

1. **Coordinator** polls API once per day
2. **API client** handles authentication + fetches `/o/scripting/usage-service`
3. **Sensors** read from coordinator's cached data
4. On **auth failure** → persistent notification to user, retry next poll

## Technical Details

### API Client (`api.py`)
- Login: POST to `https://my.overgas.bg/c/portal/login` with form data
- Fetch: GET `https://my.overgas.bg/o/scripting/usage-service` with session cookies
- Parse JSON response, extract `Gas` array

### Update Coordinator
- `DataUpdateCoordinator` with 24-hour interval
- Handles session refresh on 401/403 responses
- Calculates yearly total by summing all periods for current year

### Error Handling
- Auth failure → `ConfigEntryAuthFailed` exception → shows "Reauthenticate" in UI
- Network error → silent retry next poll
- Invalid data → log warning, keep previous values

### HACS Compatibility
- `hacs.json` with `iot_class: cloud_polling`
- README with installation instructions
- Semantic versioning for releases

## API Response Format

```json
{
    "Gas": [
        {
            "year": 2025,
            "period_name": "11-2025",
            "period_no": 11,
            "sum": 0.124,
            "uom": "m3",
            "product_name": "Gas"
        }
    ]
}
```

## Decisions

- **Single property only** for initial version (multiple properties can be added later)
- **24-hour polling interval** (monthly data doesn't change frequently)
- **Simple retry on network errors** (wait for next poll)
- **User notification on auth failures** (requires user action)
