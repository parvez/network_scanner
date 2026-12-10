"""Presence entities for the devices in Known devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import ScannerEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .coordinator import NetworkScannerConfigEntry, NetworkScannerCoordinator

# Scans run one at a time in the coordinator; entities only read results.
PARALLEL_UPDATES = 0


def _unique_id(entry_id: str, mac: str) -> str:
    # Per entry: two networks can both name the same device.
    return f"{entry_id}_{mac}"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NetworkScannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Track each named device, adding trackers as devices are named."""
    coordinator = entry.runtime_data

    # Saving Settings reloads the entry: drop trackers of devices taken out
    # of Known devices, rather than leave them unavailable forever.
    registry = er.async_get(hass)
    wanted = {_unique_id(entry.entry_id, mac) for mac in coordinator.known_devices}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == Platform.DEVICE_TRACKER and entity.unique_id not in wanted:
            registry.async_remove(entity.entity_id)
            if entity.device_id is not None:
                _async_unlink_device(hass, entry.entry_id, entity.device_id)

    tracked: set[str] = set()

    @callback
    def _add_named_devices() -> None:
        new = [mac for mac in coordinator.known_devices if mac not in tracked]
        if new:
            tracked.update(new)
            async_add_entities(NetworkScannerTracker(coordinator, mac) for mac in new)

    _add_named_devices()
    entry.async_on_unload(coordinator.async_add_listener(_add_named_devices))


@callback
def _async_unlink_device(hass: HomeAssistant, entry_id: str, device_id: str) -> None:
    """Take the entry off another integration's device once none of its entities
    are on it, so the device no longer lists Network Scanner."""
    if any(
        entity.config_entry_id == entry_id
        for entity in er.async_entries_for_device(
            er.async_get(hass), device_id, include_disabled_entities=True
        )
    ):
        return
    devices = dr.async_get(hass)
    device = devices.async_get(device_id)
    if device is not None and entry_id in device.config_entries:
        devices.async_update_device(device_id, remove_config_entry_id=entry_id)


class NetworkScannerTracker(
    CoordinatorEntity[NetworkScannerCoordinator], ScannerEntity
):
    """Home while a named device is in the active list, away otherwise.

    It has no device of its own: Home Assistant attaches it to the device
    another integration added with the same MAC address, if there is one.
    """

    def __init__(self, coordinator: NetworkScannerCoordinator, mac: str) -> None:
        """Initialize the tracker."""
        super().__init__(coordinator)
        self._mac = mac
        self._attr_mac_address = mac
        self._connected = False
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
        """Before the first scan, only a recent sighting is enough to say home.

        Otherwise the tracker waits for the scan: showing away and then home
        moments later would mark people as gone after every long restart.
        """
        if self.coordinator.data is None:
            return self._connected
        return super().available

    @callback
    def _handle_coordinator_update(self) -> None:
        """Follow the latest lists and names."""
        self._follow_lists()
        super()._handle_coordinator_update()

    def _follow_lists(self) -> None:
        """Take the name, state and addresses from the lists (or, before the
        first scan, from the device memory)."""
        coordinator = self.coordinator
        if (known := coordinator.known_devices.get(self._mac)) is not None:
            self._attr_name = known.name
        found: dict[str, Any] | None = None
        if coordinator.data is None:
            remembered = coordinator.memory.get(self._mac)
            self._connected = (
                remembered is not None
                and remembered.last_seen
                >= dt_util.utcnow() - coordinator.inactive_after
            )
            if remembered is not None:
                found = {"ip": remembered.ip, "hostname": remembered.hostname}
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
