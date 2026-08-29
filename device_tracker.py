"""Device tracker platform for the Taxsys integration.

Tracks the taxi's live GPS position while the driver is en-route.
State is 'not_home' while driving (GPS active) and 'home' otherwise.

Notes:
- API returns 'wgngps_lon' (not 'lng' — the original code had a typo)
- GPS fields are only populated between driver-start and drop-off
- State is 'not_home' when driving, 'home' when not — the CORRECT mapping
  (the original repo had this inverted)
"""

import logging

from homeassistant.components.device_tracker import TrackerEntity, SourceType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TaxsysCoordinator
from .strings import get_string

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Taxsys device tracker from a config entry."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]
    lang = entry.data.get("language", "nl")
    async_add_entities([TaxiLocationTracker(coordinator, entry, lang)])


class TaxiLocationTracker(CoordinatorEntity, TrackerEntity):
    """Tracks the taxi's live GPS position."""

    _attr_icon = "mdi:taxi"

    def __init__(
        self,
        coordinator: TaxsysCoordinator,
        entry: ConfigEntry,
        lang: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_name = get_string(lang, "location")
        self._attr_unique_id = f"{entry.entry_id}_taxi_location"

    def _gps(self) -> dict | None:
        data = self.coordinator.data or {}
        return data.get("active_gps")  # None when driver is not en-route

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def state(self) -> str:
        # 'not_home' while driving (GPS active); 'home' otherwise.
        return "not_home" if self._gps() else "home"

    @property
    def latitude(self) -> float | None:
        gps = self._gps()
        return gps["lat"] if gps else None

    @property
    def longitude(self) -> float | None:
        gps = self._gps()
        return gps["lon"] if gps else None  # API key is 'lon', not 'lng'

    @property
    def extra_state_attributes(self) -> dict:
        gps = self._gps()
        if gps:
            return {"address": gps.get("address", "")}
        return {}
