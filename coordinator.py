"""DataUpdateCoordinator for the Taxsys integration.

Wraps the synchronous TaxsysClient in hass.async_add_executor_job so the
blocking curl_cffi calls never run on the event loop.
"""

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TaxsysClient, TaxsysError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class TaxsysCoordinator(DataUpdateCoordinator):
    """Coordinator: fetches ride data on a timer via executor thread."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self._client = TaxsysClient(
            username=entry.data["username"],
            password_hash=entry.data["password_hash"],  # pre-hashed SHA512("BSA"+pw)
            company=entry.data.get("company_code", "g-wda"),
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )

    async def _async_update_data(self) -> dict:
        """Fetch data from the Taxsys portal (runs in executor thread)."""
        try:
            return await self.hass.async_add_executor_job(self._client.fetch_all)
        except TaxsysError as exc:
            raise UpdateFailed(f"Taxsys error: {exc}") from exc
