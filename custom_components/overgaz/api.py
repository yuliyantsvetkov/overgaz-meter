"""API client for Overgaz Bulgaria."""

import logging
import re
from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import BASE_URL, LOGIN_URL, MEASUREMENTS_URL

_LOGGER = logging.getLogger(__name__)

SIGNED_IN = re.compile(r"isSignedIn:\s*function\(\)\s*\{\s*return true")


class OvergazAuthError(Exception):
    """Exception for authentication errors."""


class OvergazConnectionError(Exception):
    """Exception for connection errors."""


class OvergazLoginError(OvergazConnectionError):
    """The portal did not sign us in, but did not say why.

    A wrong password and a fault in the portal can look the same.
    """


@dataclass
class GasUsageData:
    """Gas usage data container."""

    current_month_usage: float | None
    current_month_name: str
    current_year: int
    current_month: int
    yearly_total: float | None
    months_in_yearly_total: int
    meter_reading: float | None
    # (year, month, m³) for every month returned by the portal, oldest first
    monthly: list[tuple[int, int, float]]


def parse_measurements(data: dict[str, Any]) -> GasUsageData:
    """Parse the response of the measurements endpoint."""
    rows = sorted(
        (
            row
            for row in data.get("resource") or []
            if str(row.get("product_id", "")).upper() == "GAS"
        ),
        key=lambda row: (row["period_start"], row.get("create_date") or ""),
    )

    if not rows:
        _LOGGER.warning("No gas measurements in API response")
        return GasUsageData(None, "", 0, 0, None, 0, None, [])

    # A month can have more than one row, for example when a meter is replaced
    months: dict[tuple[int, int], float] = {}
    for row in rows:
        key = (int(row["period_start"][:4]), int(row["period_start"][5:7]))
        # consumption_amount is in thousands of m³
        months[key] = months.get(key, 0.0) + (row.get("consumption_amount") or 0) * 1000

    latest = rows[-1]
    year, month = max(months)
    this_year = [value for (y, _), value in months.items() if y == year]

    return GasUsageData(
        current_month_usage=round(months[(year, month)], 3),
        current_month_name=latest.get("period_name", ""),
        current_year=year,
        current_month=month,
        yearly_total=round(sum(this_year), 3),
        months_in_yearly_total=len(this_year),
        meter_reading=latest.get("new_reading"),
        monthly=[(y, m, round(value, 3)) for (y, m), value in sorted(months.items())],
    )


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
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60)
            )
        return self._session

    async def authenticate(self) -> bool:
        """Authenticate with the Overgaz portal."""
        session = await self._ensure_session()
        session.cookie_jar.clear()

        login_data = {
            "login": self._username,
            "password": self._password,
        }

        try:
            # The portal expects a session cookie before the login request
            async with session.get(BASE_URL) as response:
                if response.status != 200:
                    raise OvergazConnectionError(
                        f"Server returned status {response.status}"
                    )

            # The portal labels its error page as gzip when it is not
            async with session.post(
                LOGIN_URL,
                data=login_data,
                headers={"Accept-Encoding": "identity"},
            ) as response:
                # A JSESSIONID cookie is set for anonymous visitors too, so look at
                # the page. Rejected credentials can also come back as HTTP 500.
                if SIGNED_IN.search(await response.text()):
                    _LOGGER.debug("Authentication successful")
                    return True
                if response.status in (401, 403):
                    raise OvergazAuthError("Invalid credentials")
                if response.status in (200, 500):
                    raise OvergazLoginError("Login was not accepted")
                raise OvergazConnectionError(
                    f"Server returned status {response.status}"
                )

        except (aiohttp.ClientError, TimeoutError) as err:
            raise OvergazConnectionError(f"Connection error: {err}") from err

    async def _fetch_measurements(self) -> dict[str, Any] | None:
        """Return the measurements, or None if the portal did not send JSON."""
        session = await self._ensure_session()

        try:
            async with session.get(MEASUREMENTS_URL) as response:
                if response.status != 200:
                    return None
                try:
                    data = await response.json(content_type=None)
                except ValueError:
                    return None
        except (aiohttp.ClientError, TimeoutError) as err:
            raise OvergazConnectionError(f"Connection error: {err}") from err

        return data if isinstance(data, dict) and "resource" in data else None

    async def get_usage_data(self) -> GasUsageData:
        """Fetch gas usage data, logging in again if the session has expired."""
        data = await self._fetch_measurements()
        if data is None:
            # An expired session answers with HTTP 500 and an HTML page
            await self.authenticate()
            data = await self._fetch_measurements()
        if data is None:
            raise OvergazConnectionError("Invalid API response")
        return parse_measurements(data)

    async def close(self) -> None:
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()
