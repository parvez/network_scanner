"""Base entity for the Network Scanner integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .bluetooth_tracking import BluetoothTracking
from .const import CONF_IP_RANGE, DOMAIN
from .coordinator import NetworkScannerCoordinator


def service_device(coordinator: NetworkScannerCoordinator) -> DeviceInfo:
    """Return the device that an entry's own entities are on."""
    entry = coordinator.config_entry
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Network Scanner",
        manufacturer="Nmap",
        model=entry.data[CONF_IP_RANGE],
        sw_version=coordinator.scanner.nmap_version,
        entry_type=DeviceEntryType.SERVICE,
    )


class NetworkScannerEntity(CoordinatorEntity[NetworkScannerCoordinator]):
    """An entity belonging to one Network Scanner config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: NetworkScannerCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = service_device(coordinator)


class BluetoothEntity(Entity):
    """An entity that shows what an entry's Bluetooth tracking knows."""

    _attr_should_poll = False

    def __init__(self, tracking: BluetoothTracking) -> None:
        """Initialize the entity."""
        self.tracking = tracking

    @property
    def available(self) -> bool:
        """Unavailable while there is no Bluetooth adapter that works."""
        return self.tracking.listening

    async def async_added_to_hass(self) -> None:
        """Follow the updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.tracking.async_add_listener(self.async_write_ha_state)
        )
