"""Sensors for the Network Scanner integration."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import ATTR_DEVICES, ATTR_ENTRIES
from .coordinator import NetworkScannerConfigEntry, NetworkScannerCoordinator
from .entity import NetworkScannerEntity

# Scans run one at a time in the coordinator; entities only read results.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NetworkScannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            NetworkScannerDevicesSensor(coordinator),
            NetworkScannerInactiveDevicesSensor(coordinator),
            NetworkScannerLastScanSensor(coordinator),
            NetworkScannerActivitySensor(coordinator),
        ]
    )


class NetworkScannerDevicesSensor(NetworkScannerEntity, SensorEntity):
    """Number of active devices, with the device list as an attribute."""

    _attr_translation_key = "devices"
    _attr_native_unit_of_measurement = "Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    # The device list is often larger than the 16 KB the recorder stores per
    # state. Keep it on the live state for dashboards, out of the database.
    _unrecorded_attributes = frozenset({ATTR_DEVICES})

    def __init__(self, coordinator: NetworkScannerCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "devices")

    @property
    def native_value(self) -> int | None:
        """Return the number of active devices."""
        if self.coordinator.data is None:
            return None
        return len(self.coordinator.data.devices)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the active devices."""
        if self.coordinator.data is None:
            return {ATTR_DEVICES: []}
        return {ATTR_DEVICES: self.coordinator.data.devices}


class NetworkScannerInactiveDevicesSensor(NetworkScannerEntity, SensorEntity):
    """Number of named devices that are inactive, with them as an attribute."""

    _attr_translation_key = "inactive_devices"
    _attr_native_unit_of_measurement = "Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({ATTR_DEVICES})

    def __init__(self, coordinator: NetworkScannerCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "inactive_devices")

    @property
    def native_value(self) -> int | None:
        """Return the number of inactive named devices."""
        if self.coordinator.data is None:
            return None
        return len(self.coordinator.data.inactive)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the inactive named devices, most recently seen first."""
        if self.coordinator.data is None:
            return {ATTR_DEVICES: []}
        return {ATTR_DEVICES: self.coordinator.data.inactive}


class NetworkScannerLastScanSensor(NetworkScannerEntity, SensorEntity):
    """When the last successful scan finished."""

    _attr_translation_key = "last_scan"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: NetworkScannerCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "last_scan")

    @property
    def available(self) -> bool:
        """Stay available after a failed scan so the last success stays visible."""
        return self.coordinator.data is not None

    @property
    def native_value(self) -> datetime | None:
        """Return when the last successful scan finished."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.finished


class NetworkScannerActivitySensor(NetworkScannerEntity, SensorEntity):
    """When something last happened, with recent activity as an attribute."""

    _attr_translation_key = "last_activity"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({ATTR_ENTRIES})

    def __init__(self, coordinator: NetworkScannerCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "activity")

    @property
    def available(self) -> bool:
        """Stay available: activity is remembered even when a scan fails."""
        return True

    @property
    def native_value(self) -> datetime | None:
        """Return when the newest shown activity happened (ignored devices' aren't)."""
        entries = self.coordinator.activity_entries()
        return dt_util.parse_datetime(entries[0]["time"]) if entries else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return recent activity, newest first."""
        return {ATTR_ENTRIES: self.coordinator.activity_entries()}
