
from homeassistant.components.device_tracker import DeviceTrackerEntity
from .const import DOMAIN

class TaxiLocationTracker(DeviceTrackerEntity):
    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.config = entry.data
        self._attr_name = "Taxi Location" if self.config.get("language") == "en" else "Taxi Locatie"

    async def async_update(self):
        self._attr_latitude = 52.134017
        self._attr_longitude = 5.420156
        self._attr_gps = (52.134017, 5.420156)

async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    entries = hass.config_entries.async_entries(DOMAIN)
    entities = []
    for entry in entries:
        entities.append(TaxiLocationTracker(hass, entry))
    async_add_entities(entities)
