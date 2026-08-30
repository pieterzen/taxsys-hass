"""Device tracker platform for the Taxsys integration.

Reports the taxi's position as a GPS tracker entity.

Design notes:
- This is a TrackerEntity with source_type GPS. We deliberately do NOT
  override `state`: TrackerEntity derives it from the reported coordinates
  and the user's zones (home / not_home / a named zone). Overriding it
  breaks zone handling and stops the entity being offered in UI pickers
  that filter on GPS trackers.
- The portal only publishes live vehicle GPS (wgngps_*) between the moment
  the driver STARTS the ride and drop-off. Outside that window we fall back
  to the next ride's pickup coordinates so the entity always has a valid
  position. An entity that reports latitude/longitude of None is treated as
  having no location at all and is filtered out of device-tracker pickers.
- The API returns 'lon' (not 'lng').
"""

import logging

from homeassistant.components.device_tracker import SourceType, TrackerEntity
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
    """Set up the Taxsys device tracker from a config entry."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]
    lang = entry.data.get("language", "nl")
    async_add_entities([TaxiLocationTracker(coordinator, entry, lang)])


class TaxiLocationTracker(CoordinatorEntity, TrackerEntity):
    """Tracks the taxi's position (live while en-route, else next pickup)."""

    _attr_icon = "mdi:taxi"
    _attr_has_entity_name = False
    # A concrete accuracy makes the fix usable by zone/map logic.
    _attr_location_accuracy = 50
    # HASS's BaseTrackerEntity defaults entity_category to DIAGNOSTIC, which
    # hides the entity from entity/device pickers, dashboards and the map card.
    # This is a real location tracker, not diagnostics, so clear it explicitly.
    _attr_entity_category = None

    def __init__(
        self,
        coordinator: TaxsysCoordinator,
        entry: ConfigEntry,
        lang: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_name = get_string(lang, "location")
        # NOTE: unique_id suffix is '_taxi_gps'. The previous '_taxi_location'
        # entry was registered while the entity inherited HASS's default
        # entity_category=diagnostic; a fresh unique_id forces a clean registry
        # entry now that _attr_entity_category is explicitly cleared above.
        self._attr_unique_id = f"{entry.entry_id}_taxi_gps"

    # ------------------------------------------------------------------ data

    def _live_gps(self) -> dict | None:
        """Live vehicle GPS, only present while the driver is en-route."""
        data = self.coordinator.data or {}
        return data.get("active_gps")

    def _fallback_position(self) -> dict | None:
        """Pickup coordinates of the next ride, used when not en-route.

        Keeps the entity on the map (and selectable in pickers) instead of
        reporting a null position between rides.
        """
        data = self.coordinator.data or {}
        for ride in data.get("rides") or []:
            detail = ride.get("detail")
            if not detail:
                continue
            lat, lon = detail.get("lat1"), detail.get("lon1")
            if lat and lon:
                try:
                    return {
                        "lat": float(lat),
                        "lon": float(lon),
                        "address": detail.get("adr1dis", ""),
                    }
                except (TypeError, ValueError):
                    continue
        return None

    def _position(self) -> dict | None:
        return self._live_gps() or self._fallback_position()

    # -------------------------------------------------------------- entity

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        pos = self._position()
        return pos["lat"] if pos else None

    @property
    def longitude(self) -> float | None:
        pos = self._position()
        return pos["lon"] if pos else None  # API key is 'lon', not 'lng'

    @property
    def extra_state_attributes(self) -> dict:
        pos = self._position()
        live = self._live_gps() is not None
        attrs: dict = {
            # True only while the driver is actually en-route with the child.
            "en_route": live,
            "position_source": "vehicle_gps" if live else "next_pickup",
        }
        if pos and pos.get("address"):
            attrs["address"] = pos["address"]
        return attrs
