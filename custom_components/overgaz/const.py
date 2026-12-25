"""Constants for the Overgaz integration."""

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

DOMAIN = "overgaz"

# URLs
BASE_URL = "https://my.overgas.bg"
LOGIN_URL = f"{BASE_URL}/c/portal/login"
MEASUREMENTS_URL = f"{BASE_URL}/o/scripting/properties/measurements"

# Re-export for convenience
__all__ = ["DOMAIN", "BASE_URL", "LOGIN_URL", "MEASUREMENTS_URL", "CONF_USERNAME", "CONF_PASSWORD"]

# Update interval (24 hours)
UPDATE_INTERVAL_HOURS = 24

# Ask for the password again only after this many unexplained login failures,
# spread over at least this many seconds
MAX_LOGIN_FAILURES = 3
LOGIN_FAILURE_PERIOD = 12 * 3600
LOGIN_RETRY_AFTER = 6 * 3600
