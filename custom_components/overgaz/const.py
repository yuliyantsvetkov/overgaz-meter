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
