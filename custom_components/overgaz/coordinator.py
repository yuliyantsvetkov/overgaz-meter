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
