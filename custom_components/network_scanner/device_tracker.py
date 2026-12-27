"""Presence entities for the devices in Known devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import ScannerEntity, SourceType
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .bluetooth_tracking import BluetoothTracking
from .const import CONF_TRACKERS, DEFAULT_TRACKERS, DOMAIN
from .coordinator import NetworkScannerConfigEntry, NetworkScannerCoordinator
from .entity import BluetoothEntity

# Scans run one at a time in the coordinator; entities only read results.
PARALLEL_UPDATES = 0


def _unique_id(entry_id: str, mac: str) -> str:
    # Per entry: two networks can both name the same device.
    return f"{entry_id}_{mac}"


def _bluetooth_unique_id(entry_id: str, address: str) -> str:
    return f"{entry_id}_bluetooth_{address}"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NetworkScannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Track each named device, adding trackers as devices are named.

    With Create presence trackers off, there are none.
    """
    coordinator = entry.runtime_data
    enabled = entry.options.get(CONF_TRACKERS, DEFAULT_TRACKERS)
    tracking = coordinator.bluetooth

    # Saving Settings reloads the entry: drop trackers of devices taken out
    # of Known devices, or all of them once trackers are turned off, rather
    # than leave them unavailable forever.
    registry = er.async_get(hass)
    wanted: set[str] = set()
    if enabled:
        wanted |= {_unique_id(entry.entry_id, mac) for mac in coordinator.known_devices}
        if tracking is not None:
            wanted |= {
                _bluetooth_unique_id(entry.entry_id, address)
                for address in tracking.known_devices
            }
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == Platform.DEVICE_TRACKER and entity.unique_id not in wanted:
            registry.async_remove(entity.entity_id)
    _async_remove_unused_devices(hass, entry.entry_id)

    if not enabled:
        return

    tracked: set[str] = set()

    @callback
    def _add_named_devices() -> None:
        new = [mac for mac in coordinator.known_devices if mac not in tracked]
        if new:
            tracked.update(new)
            async_add_entities(NetworkScannerTracker(coordinator, mac) for mac in new)

    _add_named_devices()
    entry.async_on_unload(coordinator.async_add_listener(_add_named_devices))

    if tracking is None:
        return
    bluetooth_tracked: set[str] = set()

    @callback
    def _add_named_bluetooth_devices() -> None:
        new = [a for a in tracking.known_devices if a not in bluetooth_tracked]
        if new:
            bluetooth_tracked.update(new)
            async_add_entities(
                NetworkScannerBluetoothTracker(tracking, entry.entry_id, address)
                for address in new
            )

    _add_named_bluetooth_devices()
    entry.async_on_unload(tracking.async_add_listener(_add_named_bluetooth_devices))


@callback
def _async_remove_unused_devices(hass: HomeAssistant, entry_id: str) -> None:
    """Detach the entry from devices that none of its trackers are on any more.

    From Home Assistant 2026.8 a tracker's device is Network Scanner's own, and
    is removed. Before that it's another integration's device with the same
    MAC, which is left to that integration. The entry's own Network Scanner
    device is kept.
    """
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry_id):
        if (DOMAIN, entry_id) in device.identifiers or any(
            entity.config_entry_id == entry_id
            for entity in er.async_entries_for_device(
                entities, device.id, include_disabled_entities=True
            )
        ):
            continue
        if hasattr(device, "config_entry_id"):
            # Home Assistant 2026.8 and later: the device is the entry's own.
            devices.async_remove_device(device.id)
        else:
            devices.async_update_device(device.id, remove_config_entry_id=entry_id)


class NetworkScannerTracker(
    CoordinatorEntity[NetworkScannerCoordinator], ScannerEntity
):
    """Home while a named device is in the active list, away otherwise.

    Its device depends on the Home Assistant version:
    - before 2026.8, Home Assistant attaches it to the device another
      integration added with the same MAC address, if there is one;
    - 2026.8 to 2026.11, Home Assistant gives it a Network Scanner device of
      its own, named after the hostname or MAC address, if another integration
      knows the MAC; it's renamed to the Known devices name once added (so at
      each start the name briefly flips, which nothing shows);
    - 2026.12 and later use the device info set here.
    """

    def __init__(self, coordinator: NetworkScannerCoordinator, mac: str) -> None:
        """Initialize the tracker."""
        super().__init__(coordinator)
        self._mac = mac
        self._attr_mac_address = mac
        known = coordinator.known_devices.get(mac)
        # Home Assistant 2026.12 and later give the tracker this device. Earlier
        # versions ignore it (see the class docstring).
        self._attr_device_info = DeviceInfo(
            connections={(dr.CONNECTION_NETWORK_MAC, mac)},
            name=known.name if known else None,
        )
        self._connected = False
        # Before the first scan: home when the restart was long, unknown.
        self._unsure = False
        self._follow_lists()

    @property
    def unique_id(self) -> str:
        """Return a unique ID per entry and device."""
        return _unique_id(self.coordinator.config_entry.entry_id, self._mac)

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Enable it: the device was named on purpose."""
        return True

    @property
    def is_connected(self) -> bool:
        """Return whether the device is active."""
        return self._connected

    @property
    def available(self) -> bool:
        """Unavailable after a failed scan, and while unsure before the first one.

        A device that was home when Home Assistant stopped, longer ago than
        Mark inactive after, waits for the scan: showing away and then home
        moments later would mark people as gone after every long restart.
        """
        if not super().available:
            return False
        return self.coordinator.data is not None or not self._unsure

    async def async_added_to_hass(self) -> None:
        """Name the tracker's own device once Home Assistant has created it."""
        await super().async_added_to_hass()
        self._async_name_own_device()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Follow the latest lists and names."""
        self._follow_lists()
        self._async_name_own_device()
        super()._handle_coordinator_update()

    @callback
    def _async_name_own_device(self) -> None:
        """Give the tracker's own device the Known devices name.

        From Home Assistant 2026.8 a tracker can have a device of its own, which
        Home Assistant names after the hostname or MAC address until 2026.12,
        and shows before the tracker's name. Another integration's device
        (before 2026.8) is never renamed.
        """
        if (
            self.registry_entry is None
            or self.registry_entry.device_id is None
            or (known := self.coordinator.known_devices.get(self._mac)) is None
        ):
            return
        devices = dr.async_get(self.hass)
        device = devices.async_get(self.registry_entry.device_id)
        if (
            device is not None
            and getattr(device, "config_entry_id", None)
            == self.coordinator.config_entry.entry_id
            and device.name != known.name
        ):
            devices.async_update_device(device.id, name=known.name)

    def _follow_lists(self) -> None:
        """Take the name, state and addresses from the lists (or, before the
        first scan, from the device memory)."""
        coordinator = self.coordinator
        if (known := coordinator.known_devices.get(self._mac)) is not None:
            self._attr_name = known.name
        found: dict[str, Any] | None = None
        self._unsure = False
        if coordinator.data is None:
            remembered = coordinator.memory.get(self._mac)
            grace = coordinator.inactive_after
            self._connected = (
                remembered is not None
                and remembered.last_seen >= dt_util.utcnow() - grace
            )
            if remembered is not None:
                found = {"ip": remembered.ip, "hostname": remembered.hostname}
                # Home at the last scan before the restart, but not seen since:
                # whether it's still home isn't known until the first scan.
                latest = coordinator.memory.latest_seen
                self._unsure = (
                    not self._connected
                    and latest is not None
                    and remembered.last_seen >= latest - grace
                )
        else:
            found = next(
                (d for d in coordinator.data.devices if d["mac"] == self._mac), None
            )
            self._connected = found is not None
            if found is None:
                found = next(
                    (d for d in coordinator.data.inactive if d["mac"] == self._mac),
                    None,
                )
        self._attr_ip_address = (found or {}).get("ip") or None
        self._attr_hostname = (found or {}).get("hostname") or None


class NetworkScannerBluetoothTracker(BluetoothEntity, ScannerEntity):
    """Home while a named Bluetooth device is heard, away otherwise."""

    _attr_source_type = SourceType.BLUETOOTH_LE

    def __init__(
        self, tracking: BluetoothTracking, entry_id: str, address: str
    ) -> None:
        """Initialize the tracker."""
        super().__init__(tracking)
        self._address = address
        self._id = _bluetooth_unique_id(entry_id, address)

    @property
    def name(self) -> str | None:
        """Return the name from the Bluetooth devices list."""
        known = self.tracking.known_devices.get(self._address)
        return known.name if known else None

    @property
    def unique_id(self) -> str:
        """Return a unique ID per entry and device."""
        return self._id

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Enable it: the device was named on purpose."""
        return True

    @property
    def is_connected(self) -> bool:
        """Return whether the device has been heard recently."""
        return self.tracking.is_active(self._address)
