"""Sensor platform for the Taxsys integration.

Entity naming follows the HASS i18n convention:
  - _attr_has_entity_name = True       → name comes from translations/
  - _attr_translation_key              → key in translations/{lang}.json
  - suggested_object_id                → stable English entity_id regardless of language
  - _attr_name is NOT set (translations drive it)

Entities per ride direction (outbound = "Heen" in API, return = "Terug" in API):
  planned_departure / planned_arrival  — planned times (timestamp)
  driver                               — driver name
  status                               — ride status text
  pickup_address / dropoff_address     — addresses with lat/lon attrs
  actual_pickup / actual_dropoff       — actual times (timestamp)
  pickup_delay / dropoff_delay         — delay in minutes (measurement → recorder history)

Global:
  ride_count  — total upcoming rides; full planning list in attributes
"""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import _clean_driver_name
from .const import DOMAIN
from .coordinator import TaxsysCoordinator

_LOGGER = logging.getLogger(__name__)
AMSTERDAM = ZoneInfo("Europe/Amsterdam")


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


# ─────────────────────────────────────── setup ──────────────────────────────

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up all Taxsys sensor entities from a config entry."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SensorEntity] = []
    for direction_key, direction in [("outbound", "Heen"), ("return", "Terug")]:
        entities += [
            TaxsysPlannedDepartureSensor(coordinator, entry, direction_key, direction),
            TaxsysPlannedArrivalSensor(coordinator, entry, direction_key, direction),
            TaxsysDriverSensor(coordinator, entry, direction_key, direction),
            TaxsysStatusSensor(coordinator, entry, direction_key, direction),
            TaxsysPickupAddressSensor(coordinator, entry, direction_key, direction),
            TaxsysDropoffAddressSensor(coordinator, entry, direction_key, direction),
            TaxsysActualPickupSensor(coordinator, entry, direction_key, direction),
            TaxsysActualDropoffSensor(coordinator, entry, direction_key, direction),
            TaxsysPickupDelaySensor(coordinator, entry, direction_key, direction),
            TaxsysDropoffDelaySensor(coordinator, entry, direction_key, direction),
        ]
    entities.append(TaxsysRideCountSensor(coordinator, entry))
    async_add_entities(entities)


# ─────────────────────────────────────── base classes ───────────────────────

class _TaxsysBase(CoordinatorEntity, SensorEntity):
    """Shared base: coordinator wiring + ride-list accessor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TaxsysCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry

    def _rides(self) -> list[dict]:
        return (self.coordinator.data or {}).get("rides", [])


class _TaxsysDirectionBase(_TaxsysBase):
    """Base for sensors bound to a specific ride direction (Heen or Terug).

    Finds the first ride of the matching direction in the coordinator data.
    The list is chronological so this is today's ride (even when Voltooid)
    or the next scheduled one once today's drops off the list.
    """

    def __init__(
        self,
        coordinator: TaxsysCoordinator,
        entry: ConfigEntry,
        direction_key: str,   # "outbound" | "return" — used in translation key / unique_id
        direction: str,       # "Heen" | "Terug" — matched against API value
    ) -> None:
        super().__init__(coordinator, entry)
        self._direction_key = direction_key
        self._direction = direction

    # ── data accessors ───────────────────────────────────────────────────────

    def _ride(self) -> dict | None:
        """Return the next upcoming ride for this direction.

        Prefers a non-completed ride (Gepland/active) over a completed one,
        so in the evening the sensors advance to tomorrow's ride automatically.
        Falls back to the most recent completed ride if nothing upcoming exists.
        """
        completed = None
        for ride in self._rides():
            if ride.get("summary", {}).get("direction", "").lower() != self._direction.lower():
                continue
            d = ride.get("detail") or {}
            s = ride.get("summary", {})
            status = d.get("data_status") or s.get("status", "")
            if status != "Voltooid":
                return ride  # first non-completed ride wins
            if completed is None:
                completed = ride
        return completed

    def _summary(self) -> dict:
        ride = self._ride()
        return ride["summary"] if ride else {}

    def _detail(self) -> dict:
        ride = self._ride()
        return (ride.get("detail") or {}) if ride else {}

    def _planned_departure(self) -> datetime | None:
        d, s = self._detail(), self._summary()
        return parse_taxsys_dt(
            d.get("routedatum1") or s.get("date"),
            d.get("ot") or s.get("depart"),
        )

    def _planned_arrival(self) -> datetime | None:
        d, s = self._detail(), self._summary()
        return parse_taxsys_dt(
            d.get("routedatum1") or s.get("date"),
            d.get("at") or s.get("arrive"),
        )

    def _actual_pickup(self) -> datetime | None:
        d = self._detail()
        return parse_taxsys_dt(d.get("routedatum1"), d.get("data_instap"))

    def _actual_dropoff(self) -> datetime | None:
        d = self._detail()
        return parse_taxsys_dt(d.get("routedatum1"), d.get("data_uitstap"))


# ─────────────────────────────────── per-direction sensors ──────────────────

class TaxsysPlannedDepartureSensor(_TaxsysDirectionBase):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:bus-clock"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_planned_departure"
        self._attr_translation_key = f"{direction_key}_planned_departure"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_planned_departure"

    @property
    def native_value(self) -> datetime | None:
        return self._planned_departure()

    @property
    def extra_state_attributes(self) -> dict:
        d, s = self._detail(), self._summary()
        return {
            "date": d.get("routedatum1") or s.get("date"),
            "weekday": d.get("routedatum3") or s.get("weekday"),
            "ride_number": d.get("routenr") or s.get("routenr"),
        }


class TaxsysPlannedArrivalSensor(_TaxsysDirectionBase):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:bus-clock"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_planned_arrival"
        self._attr_translation_key = f"{direction_key}_planned_arrival"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_planned_arrival"

    @property
    def native_value(self) -> datetime | None:
        return self._planned_arrival()


class TaxsysDriverSensor(_TaxsysDirectionBase):
    _attr_icon = "mdi:account"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_driver"
        self._attr_translation_key = f"{direction_key}_driver"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_driver"

    @property
    def native_value(self) -> str | None:
        d, s = self._detail(), self._summary()
        raw = d.get("chf_displaynaam") or d.get("wgn_displaynaam") or s.get("driver")
        return _clean_driver_name(raw) or None


class TaxsysStatusSensor(_TaxsysDirectionBase):
    _attr_icon = "mdi:information-outline"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_status"
        self._attr_translation_key = f"{direction_key}_status"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_status"

    @property
    def native_value(self) -> str | None:
        d, s = self._detail(), self._summary()
        return d.get("data_status") or s.get("status") or None


class TaxsysPickupAddressSensor(_TaxsysDirectionBase):
    _attr_icon = "mdi:map-marker-up"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_pickup_address"
        self._attr_translation_key = f"{direction_key}_pickup_address"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_pickup_address"

    @property
    def native_value(self) -> str | None:
        d, s = self._detail(), self._summary()
        return d.get("adr1dis") or s.get("pickup") or None

    @property
    def extra_state_attributes(self) -> dict:
        d = self._detail()
        attrs: dict = {}
        try:
            if d.get("lat1") and d.get("lon1"):
                attrs["latitude"] = float(d["lat1"])
                attrs["longitude"] = float(d["lon1"])
        except (ValueError, TypeError):
            pass
        return attrs


class TaxsysDropoffAddressSensor(_TaxsysDirectionBase):
    _attr_icon = "mdi:map-marker-down"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_dropoff_address"
        self._attr_translation_key = f"{direction_key}_dropoff_address"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_dropoff_address"

    @property
    def native_value(self) -> str | None:
        d, s = self._detail(), self._summary()
        return d.get("adr2dis") or s.get("dropoff") or None

    @property
    def extra_state_attributes(self) -> dict:
        d = self._detail()
        attrs: dict = {}
        try:
            if d.get("lat2") and d.get("lon2"):
                attrs["latitude"] = float(d["lat2"])
                attrs["longitude"] = float(d["lon2"])
        except (ValueError, TypeError):
            pass
        return attrs


class TaxsysActualPickupSensor(_TaxsysDirectionBase):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-in"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_actual_pickup"
        self._attr_translation_key = f"{direction_key}_actual_pickup"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_actual_pickup"

    @property
    def native_value(self) -> datetime | None:
        return self._actual_pickup()


class TaxsysActualDropoffSensor(_TaxsysDirectionBase):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-out"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_actual_dropoff"
        self._attr_translation_key = f"{direction_key}_actual_dropoff"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_actual_dropoff"

    @property
    def native_value(self) -> datetime | None:
        return self._actual_dropoff()


class TaxsysPickupDelaySensor(_TaxsysDirectionBase):
    """Pickup delay in minutes (negative = early). Recorded for trend history."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:clock-alert-outline"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_pickup_delay"
        self._attr_translation_key = f"{direction_key}_pickup_delay"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_pickup_delay"

    @property
    def native_value(self) -> int | None:
        return _delay_minutes(self._actual_pickup(), self._planned_departure())


class TaxsysDropoffDelaySensor(_TaxsysDirectionBase):
    """Dropoff delay in minutes (negative = early). Recorded for trend history."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:clock-alert-outline"

    def __init__(self, coordinator, entry, direction_key, direction):
        super().__init__(coordinator, entry, direction_key, direction)
        self._attr_unique_id = f"{entry.entry_id}_{direction_key}_dropoff_delay"
        self._attr_translation_key = f"{direction_key}_dropoff_delay"

    @property
    def suggested_object_id(self) -> str:
        return f"taxi_{self._direction_key}_dropoff_delay"

    @property
    def native_value(self) -> int | None:
        return _delay_minutes(self._actual_dropoff(), self._planned_arrival())


# ─────────────────────────────────────── global sensors ─────────────────────

class TaxsysRideCountSensor(_TaxsysBase):
    """Total number of upcoming rides with full planning list in attributes."""

    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "rides"
    _attr_translation_key = "ride_count"

    def __init__(self, coordinator: TaxsysCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_ride_count"

    @property
    def suggested_object_id(self) -> str:
        return "taxi_ride_count"

    @property
    def native_value(self) -> int:
        return len(self._rides())

    @property
    def extra_state_attributes(self) -> dict:
        rides = []
        for ride in self._rides():
            s = ride.get("summary", {})
            d = ride.get("detail") or {}
            driver_raw = (
                d.get("chf_displaynaam") or d.get("wgn_displaynaam") or s.get("driver")
            )
            rides.append({
                "date": d.get("routedatum1") or s.get("date"),
                "weekday": d.get("routedatum3") or s.get("weekday"),
                "direction": s.get("direction"),
                "departure": d.get("ot") or s.get("depart"),
                "arrival": d.get("at") or s.get("arrive"),
                "driver": _clean_driver_name(driver_raw),
                "status": d.get("data_status") or s.get("status"),
                "pickup": d.get("adr1dis") or s.get("pickup"),
                "dropoff": d.get("adr2dis") or s.get("dropoff"),
                "actual_pickup": d.get("data_instap"),
                "actual_dropoff": d.get("data_uitstap"),
            })
        return {"planning": rides}
