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
