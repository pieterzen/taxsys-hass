"""Sensor platform for the Taxsys integration.

Exposes per-ride data as sensors:
  - TaxsysNextDepartureSensor  — departure time of the next scheduled ride
  - TaxsysNextDriverSensor     — driver name for the next ride
  - TaxsysRideCountSensor      — number of upcoming scheduled rides
"""

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import _clean_driver_name
from .const import DOMAIN
from .coordinator import TaxsysCoordinator
from .strings import get_string

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Taxsys sensor entities from a config entry."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]
    lang = entry.data.get("language", "nl")
    async_add_entities(
        [
            TaxsysNextDepartureSensor(coordinator, entry, lang),
            TaxsysNextDriverSensor(coordinator, entry, lang),
            TaxsysRideCountSensor(coordinator, entry, lang),
        ]
    )


# ------------------------------------------------------------------ base

class _TaxsysSensorBase(CoordinatorEntity, SensorEntity):
    def __init__(
        self,
        coordinator: TaxsysCoordinator,
        entry: ConfigEntry,
        lang: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._lang = lang

    def _rides(self) -> list[dict]:
        """Return the list of ride dicts from coordinator data (safe)."""
        data = self.coordinator.data or {}
        return data.get("rides", [])

    def _next_ride(self) -> dict | None:
        """Return the summary dict for the first upcoming ride, or None."""
        for item in self._rides():
            s = item.get("summary", {})
            if s:
                return s
        return None

    def _next_detail(self) -> dict | None:
        """Return the detail dict for the first upcoming ride, or None."""
        for item in self._rides():
            d = item.get("detail")
            if d:
                return d
        return None


# ----------------------------------------------------------------- sensors

class TaxsysNextDepartureSensor(_TaxsysSensorBase):
    """Next scheduled taxi departure time."""

    _attr_icon = "mdi:bus-clock"

    def __init__(self, coordinator, entry, lang):
        super().__init__(coordinator, entry, lang)
        self._attr_name = get_string(lang, "departure")
        self._attr_unique_id = f"{entry.entry_id}_next_departure"

    @property
    def native_value(self) -> str | None:
        # Prefer detail (richer); fall back to summary.
        detail = self._next_detail()
        if detail:
            return detail.get("ot") or detail.get("at")
        summary = self._next_ride()
        if summary:
            return summary.get("depart") or None
        return None

    @property
    def extra_state_attributes(self) -> dict:
        summary = self._next_ride()
        detail = self._next_detail()
        attrs: dict = {}
        if summary:
            attrs.update(
                {
                    "date": summary.get("date"),
                    "weekday": summary.get("weekday"),
                    "direction": summary.get("direction"),
                    "pickup": summary.get("pickup"),
                    "dropoff": summary.get("dropoff"),
                    "status": summary.get("status"),
                }
            )
        if detail:
            attrs.update(
                {
                    "arrive": detail.get("at"),
                    "pickup_address": detail.get("adr1dis"),
                    "dropoff_address": detail.get("adr2dis"),
                    "ride_status": detail.get("data_status1"),
                }
            )
        return attrs


class TaxsysNextDriverSensor(_TaxsysSensorBase):
    """Driver name for the next scheduled taxi ride."""

    _attr_icon = "mdi:account"

    def __init__(self, coordinator, entry, lang):
        super().__init__(coordinator, entry, lang)
        self._attr_name = get_string(lang, "driver")
        self._attr_unique_id = f"{entry.entry_id}_next_driver"

    @property
    def native_value(self) -> str | None:
        detail = self._next_detail()
        if detail:
            raw = detail.get("chf_displaynaam") or detail.get("wgn_displaynaam")
            # Normalise so the detail path and the ride-list path agree
            # (list HTML yields '0309 - BART', detail yields 'BART').
            return _clean_driver_name(raw) or None
        summary = self._next_ride()
        if summary:
            return _clean_driver_name(summary.get("driver")) or None
        return None


class TaxsysRideCountSensor(_TaxsysSensorBase):
    """Number of upcoming taxi rides."""

    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "rides"

    def __init__(self, coordinator, entry, lang):
        super().__init__(coordinator, entry, lang)
        self._attr_name = get_string(lang, "ride_count")
        self._attr_unique_id = f"{entry.entry_id}_ride_count"

    @property
    def native_value(self) -> int:
        return len(self._rides())
