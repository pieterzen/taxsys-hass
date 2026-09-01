"""Calendar platform for the Taxsys integration.

Exposes all upcoming taxi rides as CalendarEvents on calendar.taxi_planning.
This integrates with the HASS Calendar panel, calendar cards, and allows
time-based automations ("30 minutes before next ride starts").

Event fields:
  summary     — "Taxi Heen · BART" / "Taxi Terug · BART"
  start/end   — planned departure → planned arrival (aware datetimes)
  location    — pickup address (displayed on map in calendar card)
  description — pickup → dropoff address; actual times when completed
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import _clean_driver_name
from .const import DOMAIN
from .coordinator import TaxsysCoordinator
from .sensor import parse_taxsys_dt

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Taxsys calendar entity."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TaxsysPlanningCalendar(coordinator, entry)])


def _ride_to_event(ride: dict) -> CalendarEvent | None:
    """Convert a coordinator ride dict to a CalendarEvent, or None on bad data."""
    s = ride.get("summary", {})
    d = ride.get("detail") or {}

    date = d.get("routedatum1") or s.get("date")
    start = parse_taxsys_dt(date, d.get("ot") or s.get("depart"))
    end = parse_taxsys_dt(date, d.get("at") or s.get("arrive"))
    if start is None:
        return None
    if end is None or end <= start:
        end = start + timedelta(hours=1)

    direction = s.get("direction", "")
    driver_raw = (
        d.get("chf_displaynaam") or d.get("wgn_displaynaam") or s.get("driver", "")
    )
    driver = _clean_driver_name(driver_raw) or "?"
    summary = f"Taxi {direction} · {driver}"

    pickup = d.get("adr1dis") or s.get("pickup", "")
    dropoff = d.get("adr2dis") or s.get("dropoff", "")
    actual_pickup = d.get("data_instap", "")
    actual_dropoff = d.get("data_uitstap", "")
    status = d.get("data_status") or s.get("status", "")

    desc_lines = [
        f"Van: {pickup}",
        f"Naar: {dropoff}",
        f"Status: {status}",
    ]
    if actual_pickup:
        desc_lines.append(f"Werkelijk ophalen: {actual_pickup}")
    if actual_dropoff:
        desc_lines.append(f"Werkelijk afzetten: {actual_dropoff}")
    description = "\n".join(desc_lines)

    # routenr is unique per ride — combine with date for a stable uid
    routenr = d.get("routenr") or s.get("routenr", "")
    routedatum = d.get("routedatum") or s.get("routedatum", "")
    uid = f"taxsys_{routedatum}_{routenr}" if routenr else None

    return CalendarEvent(
        summary=summary,
        start=start,
        end=end,
        location=pickup,
        description=description,
        uid=uid,
    )


class TaxsysPlanningCalendar(CoordinatorEntity, CalendarEntity):
    """All upcoming taxi rides as a native HASS calendar."""

    _attr_name = None
    _attr_has_entity_name = True
    _attr_translation_key = "planning"
    _attr_icon = "mdi:taxi"
    _attr_initial_color = "#F9A825"

    def __init__(
        self,
        coordinator: TaxsysCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_planning_calendar"

    @property
    def suggested_object_id(self) -> str:
        return "taxi_planning"

    def _all_events(self) -> list[CalendarEvent]:
        rides = (self.coordinator.data or {}).get("rides", [])
        events = []
        for ride in rides:
            ev = _ride_to_event(ride)
            if ev is not None:
                events.append(ev)
        return sorted(events, key=lambda e: e.start)

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next upcoming event (drives calendar state)."""
        from homeassistant.util import dt as dt_util
        now = dt_util.now()
        for ev in self._all_events():
            if ev.end_datetime_local >= now:
                return ev
        return None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return events within the requested date range (called by HASS calendar panel)."""
        return [
            ev for ev in self._all_events()
            if ev.start_datetime_local < end_date
            and ev.end_datetime_local > start_date
        ]
