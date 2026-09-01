"""Binary sensor platform for the Taxsys integration.

binary_sensor.taxi_onderweg — on while the driver is actively en route with Alex.
Currently the en_route flag is buried inside device_tracker attributes; surfacing
it as a dedicated binary sensor makes automations clean and readable:

  trigger:
    - platform: state
      entity_id: binary_sensor.taxi_onderweg
      to: "on"
  action:
    - notify: "Alex zit in de taxi"
"""

from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TaxsysCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Taxsys binary sensor."""
    coordinator: TaxsysCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TaxsysEnRouteSensor(coordinator, entry)])


class TaxsysEnRouteSensor(CoordinatorEntity, BinarySensorEntity):
    """On while the driver is actively driving Alex (live GPS is present)."""

    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_icon = "mdi:taxi"
    _attr_has_entity_name = True
    _attr_translation_key = "en_route"

    def __init__(
        self,
        coordinator: TaxsysCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_en_route"

    @property
    def suggested_object_id(self) -> str:
        return "taxi_en_route"

    @property
    def is_on(self) -> bool:
        """True only while wgngps_* is populated (driver started, not yet dropped off)."""
        return (self.coordinator.data or {}).get("active_gps") is not None

    @property
    def extra_state_attributes(self) -> dict:
        gps = (self.coordinator.data or {}).get("active_gps")
        if gps:
            return {
                "latitude": gps.get("lat"),
                "longitude": gps.get("lon"),
                "address": gps.get("address", ""),
            }
        return {}
