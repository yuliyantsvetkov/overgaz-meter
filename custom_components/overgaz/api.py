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
    # Cumulative total across all available history (for Energy Dashboard)
    cumulative_total: float
    cumulative_months: int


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
                    if "JSESSIONID" in session.cookie_jar.filter_cookies(BASE_URL):
                        _LOGGER.debug("Authentication successful")
                        return True
                    _LOGGER.error("Authentication failed: no session cookie")
                    raise OvergazAuthError("Invalid credentials")
                elif response.status in (401, 403):
                    _LOGGER.error("Authentication failed: status=%s", response.status)
                    raise OvergazAuthError("Invalid credentials")
                else:
                    _LOGGER.error("Server error during authentication: status=%s", response.status)
                    raise OvergazConnectionError(f"Server returned status {response.status}")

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

                try:
                    data = await response.json()
                except (aiohttp.ContentTypeError, ValueError) as err:
                    _LOGGER.error("Invalid JSON response from API: %s", err)
                    raise OvergazConnectionError(f"Invalid API response: {err}") from err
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
                cumulative_total=0.0,
                cumulative_months=0,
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

        # Calculate cumulative total across all available history
        cumulative_total = 0.0
        for entry in gas_data:
            cumulative_total += entry.get("sum", 0.0)

        # API returns values in x1000 m³, multiply by 1000 to get actual m³
        multiplier = 1000

        return GasUsageData(
            current_month_usage=round(latest.get("sum", 0.0) * multiplier, 3),
            current_month_name=latest.get("period_name", ""),
            current_year=current_year,
            current_month=latest.get("period_no", 0),
            yearly_total=round(yearly_total * multiplier, 3),
            months_in_yearly_total=months_count,
            cumulative_total=round(cumulative_total * multiplier, 3),
            cumulative_months=len(gas_data),
        )

    async def close(self) -> None:
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()
