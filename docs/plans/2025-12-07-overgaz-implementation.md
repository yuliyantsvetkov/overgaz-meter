# Overgaz HACS Integration Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Home Assistant HACS integration that fetches monthly gas consumption from Overgaz Bulgaria portal.

**Architecture:** Custom component with DataUpdateCoordinator polling API daily. API client handles Liferay session authentication. Two sensors expose current month and yearly total consumption.

**Tech Stack:** Python 3.11+, Home Assistant Core, aiohttp, HACS

---

### Task 1: Project Structure and Constants

**Files:**
- Create: `custom_components/overgaz/__init__.py`
- Create: `custom_components/overgaz/const.py`
- Create: `custom_components/overgaz/manifest.json`

**Step 1: Create directory structure**

```bash
mkdir -p custom_components/overgaz
```

**Step 2: Create manifest.json**

```json
{
  "domain": "overgaz",
  "name": "Overgaz Bulgaria",
  "codeowners": [],
  "config_flow": true,
  "dependencies": [],
  "documentation": "https://github.com/yuli/overgaz-meter",
  "iot_class": "cloud_polling",
  "issue_tracker": "https://github.com/yuli/overgaz-meter/issues",
  "requirements": [],
  "version": "1.0.0"
}
```

**Step 3: Create const.py**

```python
"""Constants for the Overgaz integration."""

DOMAIN = "overgaz"

# URLs
BASE_URL = "https://my.overgas.bg"
LOGIN_URL = f"{BASE_URL}/c/portal/login"
USAGE_URL = f"{BASE_URL}/o/scripting/usage-service"

# Config keys
CONF_USERNAME = "username"
CONF_PASSWORD = "password"

# Update interval (24 hours)
UPDATE_INTERVAL_HOURS = 24
```

**Step 4: Create minimal __init__.py**

```python
"""The Overgaz integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN

PLATFORMS: list[str] = ["sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Overgaz from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    # Coordinator setup will be added in Task 3
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
```

**Step 5: Commit**

```bash
git add custom_components/
git commit -m "feat: add project structure with constants and manifest"
```

---

### Task 2: API Client

**Files:**
- Create: `custom_components/overgaz/api.py`

**Step 1: Create api.py with authentication and data fetching**

```python
"""API client for Overgaz Bulgaria."""

import logging
from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import BASE_URL, LOGIN_URL, USAGE_URL

_LOGGER = logging.getLogger(__name__)


class OvergazAuthError(Exception):
    """Exception for authentication errors."""


class OvergazConnectionError(Exception):
    """Exception for connection errors."""


@dataclass
class GasUsageData:
    """Gas usage data container."""

    current_month_usage: float
    current_month_name: str
    current_year: int
    current_month: int
    yearly_total: float
    months_in_yearly_total: int


class OvergazApiClient:
    """API client for Overgaz Bulgaria portal."""

    def __init__(self, username: str, password: str) -> None:
        """Initialize the API client."""
        self._username = username
        self._password = password
        self._session: aiohttp.ClientSession | None = None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def authenticate(self) -> bool:
        """Authenticate with the Overgaz portal."""
        session = await self._ensure_session()

        login_data = {
            "login": self._username,
            "password": self._password,
        }

        try:
            async with session.post(
                LOGIN_URL,
                data=login_data,
                allow_redirects=True,
            ) as response:
                # Successful login redirects to portal home
                # Check if we got redirected to an authenticated page
                if response.status == 200:
                    # Check if we have session cookies
                    if "JSESSIONID" in session.cookie_jar.filter_cookies(BASE_URL):
                        _LOGGER.debug("Authentication successful")
                        return True

                _LOGGER.error("Authentication failed: status=%s", response.status)
                raise OvergazAuthError("Invalid credentials")

        except aiohttp.ClientError as err:
            _LOGGER.error("Connection error during authentication: %s", err)
            raise OvergazConnectionError(f"Connection error: {err}") from err

    async def get_usage_data(self) -> GasUsageData:
        """Fetch gas usage data from the API."""
        session = await self._ensure_session()

        try:
            async with session.get(USAGE_URL) as response:
                if response.status == 401 or response.status == 403:
                    raise OvergazAuthError("Session expired")

                if response.status != 200:
                    raise OvergazConnectionError(
                        f"API returned status {response.status}"
                    )

                data = await response.json()
                return self._parse_usage_data(data)

        except aiohttp.ClientError as err:
            _LOGGER.error("Connection error fetching usage data: %s", err)
            raise OvergazConnectionError(f"Connection error: {err}") from err

    def _parse_usage_data(self, data: dict[str, Any]) -> GasUsageData:
        """Parse the API response into GasUsageData."""
        gas_data = data.get("Gas", [])

        if not gas_data:
            _LOGGER.warning("No gas data in API response")
            return GasUsageData(
                current_month_usage=0.0,
                current_month_name="",
                current_year=0,
                current_month=0,
                yearly_total=0.0,
                months_in_yearly_total=0,
            )

        # Sort by year and period to get the most recent
        sorted_data = sorted(
            gas_data,
            key=lambda x: (x.get("year", 0), x.get("period_no", 0)),
            reverse=True,
        )

        latest = sorted_data[0]
        current_year = latest.get("year", 0)

        # Calculate yearly total for current year
        yearly_total = 0.0
        months_count = 0
        for entry in gas_data:
            if entry.get("year") == current_year:
                yearly_total += entry.get("sum", 0.0)
                months_count += 1

        return GasUsageData(
            current_month_usage=latest.get("sum", 0.0),
            current_month_name=latest.get("period_name", ""),
            current_year=current_year,
            current_month=latest.get("period_no", 0),
            yearly_total=round(yearly_total, 3),
            months_in_yearly_total=months_count,
        )

    async def close(self) -> None:
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()
```

**Step 2: Commit**

```bash
git add custom_components/overgaz/api.py
git commit -m "feat: add API client with auth and data fetching"
```

---

### Task 3: Data Update Coordinator

**Files:**
- Modify: `custom_components/overgaz/__init__.py`
- Create: `custom_components/overgaz/coordinator.py`

**Step 1: Create coordinator.py**

```python
"""Data update coordinator for Overgaz."""

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GasUsageData, OvergazApiClient, OvergazAuthError, OvergazConnectionError
from .const import DOMAIN, UPDATE_INTERVAL_HOURS

_LOGGER = logging.getLogger(__name__)


class OvergazCoordinator(DataUpdateCoordinator[GasUsageData]):
    """Coordinator for fetching Overgaz data."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: OvergazApiClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=UPDATE_INTERVAL_HOURS),
        )
        self.entry = entry
        self.client = client

    async def _async_update_data(self) -> GasUsageData:
        """Fetch data from API."""
        try:
            return await self.client.get_usage_data()
        except OvergazAuthError as err:
            # Try to re-authenticate once
            try:
                await self.client.authenticate()
                return await self.client.get_usage_data()
            except OvergazAuthError as auth_err:
                raise ConfigEntryAuthFailed(
                    "Authentication failed. Please re-authenticate."
                ) from auth_err
        except OvergazConnectionError as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err
```

**Step 2: Update __init__.py with coordinator setup**

Replace the content of `custom_components/overgaz/__init__.py`:

```python
"""The Overgaz integration."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .api import OvergazApiClient, OvergazAuthError, OvergazConnectionError
from .const import CONF_PASSWORD, CONF_USERNAME, DOMAIN
from .coordinator import OvergazCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Overgaz from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    client = OvergazApiClient(
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
    )

    try:
        await client.authenticate()
    except OvergazAuthError as err:
        await client.close()
        raise ConfigEntryNotReady("Authentication failed") from err
    except OvergazConnectionError as err:
        await client.close()
        raise ConfigEntryNotReady(f"Connection error: {err}") from err

    coordinator = OvergazCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        coordinator: OvergazCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.client.close()

    return unload_ok
```

**Step 3: Commit**

```bash
git add custom_components/overgaz/
git commit -m "feat: add data update coordinator with auto-refresh"
```

---

### Task 4: Config Flow

**Files:**
- Create: `custom_components/overgaz/config_flow.py`
- Create: `custom_components/overgaz/strings.json`

**Step 1: Create config_flow.py**

```python
"""Config flow for Overgaz integration."""

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

from .api import OvergazApiClient, OvergazAuthError, OvergazConnectionError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


class OvergazConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Overgaz."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            client = OvergazApiClient(
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )

            try:
                await client.authenticate()
                await client.close()

                # Check if already configured
                await self.async_set_unique_id(user_input[CONF_USERNAME])
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"Overgaz ({user_input[CONF_USERNAME]})",
                    data=user_input,
                )

            except OvergazAuthError:
                errors["base"] = "invalid_auth"
            except OvergazConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            finally:
                await client.close()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthorization."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reauthorization confirmation."""
        errors: dict[str, str] = {}

        if user_input is not None:
            reauth_entry = self._get_reauth_entry()
            client = OvergazApiClient(
                username=reauth_entry.data[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )

            try:
                await client.authenticate()
                await client.close()

                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data={
                        CONF_USERNAME: reauth_entry.data[CONF_USERNAME],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )

            except OvergazAuthError:
                errors["base"] = "invalid_auth"
            except OvergazConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            finally:
                await client.close()

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
        )
```

**Step 2: Create strings.json**

```json
{
  "config": {
    "step": {
      "user": {
        "title": "Overgaz Bulgaria",
        "description": "Enter your my.overgas.bg credentials",
        "data": {
          "username": "Email",
          "password": "Password"
        }
      },
      "reauth_confirm": {
        "title": "Re-authenticate Overgaz",
        "description": "Your session has expired. Please enter your password again.",
        "data": {
          "password": "Password"
        }
      }
    },
    "error": {
      "invalid_auth": "Invalid credentials",
      "cannot_connect": "Cannot connect to Overgaz",
      "unknown": "Unexpected error"
    },
    "abort": {
      "already_configured": "Account already configured"
    }
  }
}
```

**Step 3: Commit**

```bash
git add custom_components/overgaz/
git commit -m "feat: add config flow with UI setup and reauth support"
```

---

### Task 5: Sensor Entities

**Files:**
- Create: `custom_components/overgaz/sensor.py`

**Step 1: Create sensor.py**

```python
"""Sensor platform for Overgaz integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import GasUsageData
from .const import DOMAIN
from .coordinator import OvergazCoordinator


@dataclass(frozen=True, kw_only=True)
class OvergazSensorEntityDescription(SensorEntityDescription):
    """Describes Overgaz sensor entity."""

    value_fn: Callable[[GasUsageData], float | None]
    extra_attrs_fn: Callable[[GasUsageData], dict[str, Any]] | None = None


SENSOR_TYPES: tuple[OvergazSensorEntityDescription, ...] = (
    OvergazSensorEntityDescription(
        key="current_month",
        translation_key="current_month",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda data: data.current_month_usage,
        extra_attrs_fn=lambda data: {
            "period_name": data.current_month_name,
            "year": data.current_year,
            "month": data.current_month,
        },
    ),
    OvergazSensorEntityDescription(
        key="yearly_total",
        translation_key="yearly_total",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda data: data.yearly_total,
        extra_attrs_fn=lambda data: {
            "year": data.current_year,
            "months_included": data.months_in_yearly_total,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Overgaz sensors based on a config entry."""
    coordinator: OvergazCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        OvergazSensor(coordinator, description, entry)
        for description in SENSOR_TYPES
    )


class OvergazSensor(CoordinatorEntity[OvergazCoordinator], SensorEntity):
    """Representation of an Overgaz sensor."""

    entity_description: OvergazSensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: OvergazCoordinator,
        description: OvergazSensorEntityDescription,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Overgaz Gas Meter",
            manufacturer="Overgaz",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        if self.coordinator.data is None or self.entity_description.extra_attrs_fn is None:
            return None
        return self.entity_description.extra_attrs_fn(self.coordinator.data)
```

**Step 2: Add translations for sensor names to strings.json**

Update `custom_components/overgaz/strings.json`:

```json
{
  "config": {
    "step": {
      "user": {
        "title": "Overgaz Bulgaria",
        "description": "Enter your my.overgas.bg credentials",
        "data": {
          "username": "Email",
          "password": "Password"
        }
      },
      "reauth_confirm": {
        "title": "Re-authenticate Overgaz",
        "description": "Your session has expired. Please enter your password again.",
        "data": {
          "password": "Password"
        }
      }
    },
    "error": {
      "invalid_auth": "Invalid credentials",
      "cannot_connect": "Cannot connect to Overgaz",
      "unknown": "Unexpected error"
    },
    "abort": {
      "already_configured": "Account already configured"
    }
  },
  "entity": {
    "sensor": {
      "current_month": {
        "name": "Current Month Usage"
      },
      "yearly_total": {
        "name": "Yearly Total"
      }
    }
  }
}
```

**Step 3: Commit**

```bash
git add custom_components/overgaz/
git commit -m "feat: add sensor entities for current month and yearly total"
```

---

### Task 6: HACS Configuration

**Files:**
- Create: `hacs.json`
- Create: `README.md`

**Step 1: Create hacs.json in repository root**

```json
{
  "name": "Overgaz Bulgaria",
  "render_readme": true,
  "iot_class": "cloud_polling"
}
```

**Step 2: Create README.md**

```markdown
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
```

**Step 3: Commit**

```bash
git add hacs.json README.md
git commit -m "feat: add HACS configuration and README"
```

---

### Task 7: Fix const.py to use standard HA constants

**Files:**
- Modify: `custom_components/overgaz/const.py`

**Step 1: Update const.py to use homeassistant.const**

```python
"""Constants for the Overgaz integration."""

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

DOMAIN = "overgaz"

# URLs
BASE_URL = "https://my.overgas.bg"
LOGIN_URL = f"{BASE_URL}/c/portal/login"
USAGE_URL = f"{BASE_URL}/o/scripting/usage-service"

# Re-export for convenience
__all__ = ["DOMAIN", "BASE_URL", "LOGIN_URL", "USAGE_URL", "CONF_USERNAME", "CONF_PASSWORD"]

# Update interval (24 hours)
UPDATE_INTERVAL_HOURS = 24
```

**Step 2: Update imports in other files**

In `custom_components/overgaz/__init__.py`, change:
```python
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
```
(remove CONF_PASSWORD, CONF_USERNAME from .const import)

In `custom_components/overgaz/config_flow.py`, the import is already correct.

**Step 3: Commit**

```bash
git add custom_components/overgaz/
git commit -m "refactor: use standard HA constants for username/password"
```

---

### Task 8: Final Validation

**Step 1: Verify file structure**

```bash
find custom_components -type f -name "*.py" -o -name "*.json" | sort
```

Expected output:
```
custom_components/overgaz/__init__.py
custom_components/overgaz/api.py
custom_components/overgaz/config_flow.py
custom_components/overgaz/const.py
custom_components/overgaz/coordinator.py
custom_components/overgaz/manifest.json
custom_components/overgaz/sensor.py
custom_components/overgaz/strings.json
```

**Step 2: Verify manifest.json is valid JSON**

```bash
python3 -m json.tool custom_components/overgaz/manifest.json > /dev/null && echo "Valid JSON"
```

**Step 3: Verify strings.json is valid JSON**

```bash
python3 -m json.tool custom_components/overgaz/strings.json > /dev/null && echo "Valid JSON"
```

**Step 4: Check Python syntax**

```bash
python3 -m py_compile custom_components/overgaz/__init__.py
python3 -m py_compile custom_components/overgaz/api.py
python3 -m py_compile custom_components/overgaz/config_flow.py
python3 -m py_compile custom_components/overgaz/const.py
python3 -m py_compile custom_components/overgaz/coordinator.py
python3 -m py_compile custom_components/overgaz/sensor.py
echo "All Python files have valid syntax"
```

**Step 5: Final commit if any fixes needed**

```bash
git status
# If clean, we're done!
```

---

## Summary

After completing all tasks, you will have:

1. **Working HACS integration** for Overgaz Bulgaria
2. **Two sensors**: Current month usage and yearly total
3. **Config flow** with UI setup and re-authentication support
4. **24-hour polling** with automatic session refresh
5. **HACS-compatible** repository structure
