"""DataUpdateCoordinator for the Taxsys integration.

Wraps the synchronous TaxsysClient in hass.async_add_executor_job so the
blocking curl_cffi calls never run on the event loop.
"""

import hashlib
import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TaxsysClient, TaxsysError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


def _resolve_password_hash(data: dict) -> str:
    """Return a ready-to-use SHA-512 password hash from config entry data.

    Supports two stored formats:
    - New (config_flow hashes before storing): data["password_hash"]
    - Legacy (plaintext stored with salt):     data["password"] + data.get("salt", "BSA")
    """
    if "password_hash" in data:
        return data["password_hash"]
    # Legacy format: hash on the fly
    salt = data.get("salt", "BSA")
    plaintext = data["password"]
    _LOGGER.debug("Taxsys: hashing plaintext password from legacy config entry format")
    return hashlib.sha512((salt + plaintext).encode()).hexdigest()


class TaxsysCoordinator(DataUpdateCoordinator):
    """Coordinator: fetches ride data on a timer via executor thread."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self._client = TaxsysClient(
            username=entry.data["username"].strip().lower(),
            password_hash=_resolve_password_hash(entry.data),
            company=entry.data.get("company_code", "g-wda"),
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )

    async def _async_update_data(self) -> dict:
        """Fetch data from the Taxsys portal (runs in executor thread).

        First call uses fetch_fast() (ride list only, ~5s) so HASS doesn't
        time out on startup. Subsequent calls use fetch_all() which adds
        per-ride detail (driver name, coordinates, live GPS).
        """
        try:
            if self.data is None:
                # First fetch: fast mode (no per-ride detail requests)
                result = await self.hass.async_add_executor_job(self._client.fetch_fast)
            else:
                result = await self.hass.async_add_executor_job(self._client.fetch_all)
            return result
        except TaxsysError as exc:
            raise UpdateFailed(f"Taxsys error: {exc}") from exc
