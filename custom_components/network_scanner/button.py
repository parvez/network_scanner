"""Scan now button for the Network Scanner integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import NetworkScannerConfigEntry, NetworkScannerCoordinator
from .entity import NetworkScannerEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NetworkScannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the button from a config entry."""
    async_add_entities([NetworkScannerScanButton(entry.runtime_data)])


class NetworkScannerScanButton(NetworkScannerEntity, ButtonEntity):
    """Start a scan immediately, without changing the schedule."""

    _attr_translation_key = "scan_now"

    def __init__(self, coordinator: NetworkScannerCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator, "scan_now")

    @property
    def available(self) -> bool:
        """Always allow a scan, including to retry after a failed one."""
        return True

    async def async_press(self) -> None:
        """Run a scan now."""
        await self.coordinator.async_request_refresh()
