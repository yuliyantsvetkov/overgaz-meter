"""Data update coordinator for Overgaz."""

import logging
import time
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    GasUsageData,
    OvergazApiClient,
    OvergazAuthError,
    OvergazConnectionError,
    OvergazLoginError,
)
from .const import (
    DOMAIN,
    LOGIN_FAILURE_PERIOD,
    LOGIN_RETRY_AFTER,
    MAX_LOGIN_FAILURES,
    UPDATE_INTERVAL_HOURS,
)
from .statistics import async_import_history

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

    def _reset_login_failures(self) -> None:
        self.hass.data.get(f"{DOMAIN}_login_failures", {}).pop(
            self.entry.entry_id, None
        )

    async def _async_update_data(self) -> GasUsageData:
        """Fetch data from API."""
        try:
            data = await self.client.get_usage_data()
        except OvergazAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication failed. Please re-authenticate."
            ) from err
        except OvergazLoginError as err:
            # Ask for the password only if this keeps happening, for hours. The
            # state is kept in hass.data so that it survives setup retries.
            failures = self.hass.data.setdefault(f"{DOMAIN}_login_failures", {})
            count, since = failures.get(self.entry.entry_id, (0, time.monotonic()))
            count += 1
            failures[self.entry.entry_id] = (count, since)
            if (
                count >= MAX_LOGIN_FAILURES
                and time.monotonic() - since >= LOGIN_FAILURE_PERIOD
            ):
                failures.pop(self.entry.entry_id)
                raise ConfigEntryAuthFailed(
                    "Login failed repeatedly. Please re-authenticate."
                ) from err
            # Setup retries are otherwise minutes apart; do not hammer the login
            raise UpdateFailed(
                f"Error communicating with API: {err}", retry_after=LOGIN_RETRY_AFTER
            ) from err
        except OvergazConnectionError as err:
            self._reset_login_failures()
            raise UpdateFailed(f"Error communicating with API: {err}") from err

        self._reset_login_failures()
        async_import_history(self.hass, self.entry, data)
        return data
