"""Sensors for the Network Scanner integration."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .bluetooth_tracking import BluetoothTracking, kind_name
from .const import ATTR_DEVICES, ATTR_ENTRIES, ATTR_KINDS, CONF_BLUETOOTH_KINDS
from .coordinator import NetworkScannerConfigEntry, NetworkScannerCoordinator
from .entity import BluetoothEntity, NetworkScannerEntity, service_device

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

    bluetooth: list[NetworkScannerBluetoothSensor] = []
    if (tracking := coordinator.bluetooth) is not None:
        bluetooth = [
            NetworkScannerBluetoothDevicesSensor(coordinator, tracking),
            NetworkScannerBluetoothActivitySensor(coordinator, tracking),
            *(
                NetworkScannerBluetoothKindSensor(coordinator, tracking, kind)
                for kind in entry.options.get(CONF_BLUETOOTH_KINDS, [])
            ),
        ]
    # Drop the sensors of kinds that aren't picked any more, or all of them
    # once tracking is turned off.
    registry = er.async_get(hass)
    wanted = {sensor.unique_id for sensor in bluetooth}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            entity.domain == Platform.SENSOR
            and entity.unique_id.startswith(f"{entry.entry_id}_bluetooth_")
            and entity.unique_id not in wanted
        ):
            registry.async_remove(entity.entity_id)
    async_add_entities(bluetooth)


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


class NetworkScannerBluetoothSensor(BluetoothEntity, SensorEntity):
    """A sensor for what the Bluetooth tracking knows."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NetworkScannerCoordinator,
        tracking: BluetoothTracking,
        key: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(tracking)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_bluetooth_{key}"
        self._attr_device_info = service_device(coordinator)


class NetworkScannerBluetoothDevicesSensor(NetworkScannerBluetoothSensor):
    """Number of Bluetooth devices nearby, with the lists as attributes."""

    _attr_translation_key = "bluetooth_devices"
    _attr_native_unit_of_measurement = "Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({ATTR_DEVICES, ATTR_KINDS})

    def __init__(
        self, coordinator: NetworkScannerCoordinator, tracking: BluetoothTracking
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, tracking, "devices")

    @property
    def native_value(self) -> int:
        """Return the number of devices nearby, of all kinds."""
        return len(self.tracking.active) + sum(
            kind["count"] for kind in self.tracking.kinds
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the devices that are followed, and the kinds that are counted."""
        return {
            ATTR_DEVICES: [*self.tracking.active, *self.tracking.inactive],
            ATTR_KINDS: self.tracking.kinds,
        }


class NetworkScannerBluetoothActivitySensor(NetworkScannerBluetoothSensor):
    """When something last happened, with recent Bluetooth activity as an attribute."""

    _attr_translation_key = "bluetooth_activity"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({ATTR_ENTRIES})

    def __init__(
        self, coordinator: NetworkScannerCoordinator, tracking: BluetoothTracking
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, tracking, "activity")

    @property
    def available(self) -> bool:
        """Stay available: activity is remembered."""
        return True

    @property
    def native_value(self) -> datetime | None:
        """Return when the newest shown activity happened."""
        entries = self.tracking.activity
        return dt_util.parse_datetime(entries[0]["time"]) if entries else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return recent activity, newest first."""
        return {ATTR_ENTRIES: self.tracking.activity}


class NetworkScannerBluetoothKindSensor(NetworkScannerBluetoothSensor):
    """How many devices of a kind are nearby, such as AirTags."""

    _attr_translation_key = "bluetooth_kind"
    _attr_native_unit_of_measurement = "Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: NetworkScannerCoordinator,
        tracking: BluetoothTracking,
        kind: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, tracking, f"kind_{kind}")
        self._kind = kind
        self._attr_translation_placeholders = {"kind": kind_name(kind)}

    @property
    def native_value(self) -> int:
        """Return how many there are."""
        return self.tracking.count(self._kind)
