
from homeassistant.components.device_tracker import DeviceTrackerEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .strings import get_string

async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        coordinator = hass.data[DOMAIN][entry.entry_id]
        async_add_entities([TaxiLocationTracker(hass, coordinator, entry)])

class TaxiLocationTracker(CoordinatorEntity, DeviceTrackerEntity):
    def __init__(self, hass, coordinator, entry):
        super().__init__(coordinator)
        self.hass = hass
        self.entry = entry
        self.lang = entry.data.get("language", "nl")
        self._attr_name = get_string(self.lang, "location")

    @property
    def state(self):
        loc = self.coordinator.data.get("location", {})
        return "home" if loc.get("active") else "not_home"

    @property
    def latitude(self):
        return self.coordinator.data.get("location", {}).get("lat")

    @property
    def longitude(self):
        return self.coordinator.data.get("location", {}).get("lng")
