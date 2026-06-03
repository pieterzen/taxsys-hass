
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .strings import get_string

async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        coordinator = hass.data[DOMAIN][entry.entry_id]
        async_add_entities([
            TaxiDepartureSensor(hass, coordinator, entry),
            TaxiDriverSensor(hass, coordinator, entry),
            TaxiHistorySensor(hass, coordinator, entry),
        ])

class TaxsysSensor(CoordinatorEntity):
    def __init__(self, hass, coordinator, entry):
        super().__init__(coordinator)
        self.hass = hass
        self.entry = entry
        self.lang = entry.data.get("language", "nl")

    @property
    def unique_id(self):
        return f"{self.entity_id}_{self.entry.entry_id}"

class TaxiDepartureSensor(TaxsysSensor):
    def __init__(self, hass, coordinator, entry):
        super().__init__(hass, coordinator, entry)
        self._attr_name = get_string(self.lang, "departure")

    @property
    def state(self):
        return self.coordinator.data.get("next_departure") or get_string(self.lang, "inactive")

class TaxiDriverSensor(TaxsysSensor):
    def __init__(self, hass, coordinator, entry):
        super().__init__(hass, coordinator, entry)
        self._attr_name = get_string(self.lang, "driver")

    @property
    def state(self):
        return self.coordinator.data.get("driver") or get_string(self.lang, "none")

class TaxiHistorySensor(TaxsysSensor):
    def __init__(self, hass, coordinator, entry):
        super().__init__(hass, coordinator, entry)
        self._attr_name = get_string(self.lang, "history")

    @property
    def state(self):
        return "Completed" if self.coordinator.data.get("last_ride") else "N/A"

    @property
    def extra_state_attributes(self):
        ride = self.coordinator.data.get("last_ride", {})
        return {
            get_string(self.lang, "departure_time"): ride.get("departure"),
            get_string(self.lang, "arrival_time"): ride.get("arrival"),
            get_string(self.lang, "duration"): ride.get("duration"),
        }
