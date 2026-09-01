"""Sensor platform for the Taxsys integration.

Two sensors expose all ride data, letting the frontend/automations pick
what to show instead of hard-coding one sensor per (direction x field):

  sensor.taxi_next_ride  — state = timestamp of the next upcoming ride
                            (either direction). Flat attributes carry the
                            full detail for that one ride (driver, status,
                            addresses, direction, delays).

  sensor.taxi_rides      — state = number of rides in the `rides` list.
                            The `rides` attribute is a list of dicts:
                            completed rides from the last 7 days plus all
                            upcoming rides, chronological. Each dict has
                            the same shape as the next_ride attributes.
                            Use this for history views, "next 3 rides"
                            cards, or template sensors that pick a field
                            with e.g. state_attr('sensor.taxi_rides',
                            'rides')[0].driver.

calendar.taxi_planning (calendar.py) remains the recommended way to browse
ride history/schedule on a timeline — it's driven by the same ride data.

Entity naming follows the HASS i18n convention:
  - _attr_has_entity_name = True       → name comes from translations/
  - _attr_translation_key              → key in translations/{lang}.json
  - suggested_object_id                → stable English entity_id regardless of language
  - _attr_name is NOT set (translations drive it)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import _clean_driver_name
from .const import DOMAIN
from .coordinator import TaxsysCoordinator

_LOGGER = logging.getLogger(__name__)
AMSTERDAM = ZoneInfo("Europe/Amsterdam")

HISTORY_WINDOW = timedelta(days=7)

# API direction strings ("Heen"/"Terug" from the portal HTML) mapped to a
# stable English key. Never use the API strings themselves as entity_id /
# unique_id / translation_key material — see homeassistant-custom-component
# skill, "API-language strings must NOT leak into internal entity key names".
_DIRECTION_KEY = {"heen": "outbound", "terug": "return"}


# ─────────────────────────────────────── helpers ────────────────────────────

def parse_taxsys_dt(date_str: str | None, time_str: str | None) -> datetime | None:
    """Parse Taxsys date ('31-08-26') + time ('07:38') into an aware datetime.

    Exported so calendar.py can reuse without a circular import.
    """
    if not date_str or not time_str:
        return None
    try:
        naive = datetime.strptime(f"{date_str} {time_str}", "%d-%m-%y %H:%M")
        return naive.replace(tzinfo=AMSTERDAM)
    except ValueError:
        return None


def _delay_minutes(actual: datetime | None, planned: datetime | None) -> int | None:
    """Return (actual - planned) in whole minutes, or None if either is absent."""
    if actual is None or planned is None:
        return None
    return round((actual - planned).total_seconds() / 60)


def _ride_to_dict(ride: dict) -> dict:
    """Flatten a coordinator ride (summary + detail) into one plain dict.

    This is the single canonical shape used by sensor.taxi_next_ride's
    attributes and every entry of sensor.taxi_rides' `rides` list, so
    templates/cards only need to learn one schema.
    """
    s = ride.get("summary", {})
    d = ride.get("detail") or {}

    date = d.get("routedatum1") or s.get("date")
    planned_departure = parse_taxsys_dt(date, d.get("ot") or s.get("depart"))
    planned_arrival = parse_taxsys_dt(date, d.get("at") or s.get("arrive"))
    actual_pickup = parse_taxsys_dt(d.get("routedatum1"), d.get("data_instap"))
    actual_dropoff = parse_taxsys_dt(d.get("routedatum1"), d.get("data_uitstap"))

    driver_raw = d.get("chf_displaynaam") or d.get("wgn_displaynaam") or s.get("driver")
    status = d.get("data_status") or s.get("status") or None

    raw_direction = (s.get("direction") or "").strip().lower()
    direction = _DIRECTION_KEY.get(raw_direction, raw_direction or "unknown")

    lat = lon = None
    try:
        if d.get("lat1") and d.get("lon1"):
            lat, lon = float(d["lat1"]), float(d["lon1"])
    except (ValueError, TypeError):
        pass

    return {
        "direction": direction,
        "date": date,
        "weekday": d.get("routedatum3") or s.get("weekday"),
        "ride_number": d.get("routenr") or s.get("routenr"),
        "planned_departure": planned_departure,
        "planned_arrival": planned_arrival,
        "actual_pickup": actual_pickup,
        "actual_dropoff": actual_dropoff,
        "pickup_delay": _delay_minutes(actual_pickup, planned_departure),
        "dropoff_delay": _delay_minutes(actual_dropoff, planned_arrival),
        "driver": _clean_driver_name(driver_raw) or None,
        "status": status,
        "pickup_address": d.get("adr1dis") or s.get("pickup") or None,
        "dropoff_address": d.get("adr2dis") or s.get("dropoff") or None,
        "pickup_latitude": lat,
        "pickup_longitude": lon,
        "completed": status == "Voltooid",
    }


# ─────────────────────────────────────── setup ──────────────────────────────

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Taxsys sensor entities from a config entry."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        TaxsysNextRideSensor(coordinator, entry),
        TaxsysRidesSensor(coordinator, entry),
    ])


# ─────────────────────────────────────── base ────────────────────────────────

class _TaxsysBase(CoordinatorEntity, SensorEntity):
    """Shared base: coordinator wiring + flattened-ride-list accessor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TaxsysCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry

    def _rides(self) -> list[dict]:
        """All rides from the coordinator, flattened, chronological."""
        raw = (self.coordinator.data or {}).get("rides", [])
        return [_ride_to_dict(r) for r in raw]


# ─────────────────────────────────────── sensors ─────────────────────────────

class TaxsysNextRideSensor(_TaxsysBase):
    """The single next upcoming ride, either direction.

    State is the planned departure timestamp. All other fields for that
    ride (direction, driver, addresses, status, delays) are attributes.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:taxi"
    _attr_translation_key = "next_ride"

    def __init__(self, coordinator: TaxsysCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_next_ride"

    @property
    def suggested_object_id(self) -> str:
        return "taxi_next_ride"

    def _next_ride(self) -> dict | None:
        """First ride that is not completed, in chronological order."""
        for ride in self._rides():
            if not ride["completed"]:
                return ride
        return None

    @property
    def native_value(self) -> datetime | None:
        ride = self._next_ride()
        return ride["planned_departure"] if ride else None

    @property
    def extra_state_attributes(self) -> dict:
        ride = self._next_ride()
        if not ride:
            return {}
        return dict(ride)


class TaxsysRidesSensor(_TaxsysBase):
    """All rides as a single array attribute for the frontend to iterate.

    State is the ride count. The `rides` attribute holds completed rides
    from the last HISTORY_WINDOW plus every upcoming ride, chronological.

    Note: this sensor's `rides` attribute changes shape often (times,
    statuses). Recorder history for it is not useful — exclude it in
    configuration.yaml:

        recorder:
          exclude:
            entities:
              - sensor.taxi_rides
    """

    _attr_icon = "mdi:format-list-bulleted"
    _attr_native_unit_of_measurement = "rides"
    _attr_translation_key = "rides"

    def __init__(self, coordinator: TaxsysCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_rides"

    @property
    def suggested_object_id(self) -> str:
        return "taxi_rides"

    def _windowed_rides(self) -> list[dict]:
        cutoff = dt_util.now() - HISTORY_WINDOW
        result = []
        for ride in self._rides():
            if ride["completed"]:
                ref = ride["actual_dropoff"] or ride["planned_arrival"]
                if ref is not None and ref < cutoff:
                    continue
            result.append(ride)
        return result

    @property
    def native_value(self) -> int:
        return len(self._windowed_rides())

    @property
    def extra_state_attributes(self) -> dict:
        return {"rides": self._windowed_rides()}
