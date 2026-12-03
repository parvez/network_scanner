"""Base entity for the Network Scanner integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_IP_RANGE, DOMAIN
from .coordinator import NetworkScannerCoordinator


class NetworkScannerEntity(CoordinatorEntity[NetworkScannerCoordinator]):
    """An entity belonging to one Network Scanner config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: NetworkScannerCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Network Scanner",
            manufacturer="Nmap",
            model=entry.data[CONF_IP_RANGE],
            sw_version=coordinator.scanner.nmap_version,
            entry_type=DeviceEntryType.SERVICE,
        )
