"""Diagnostics for the Network Scanner integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import (
    CONF_BLUETOOTH_DEVICES,
    CONF_BLUETOOTH_IGNORED,
    CONF_BLUETOOTH_KINDS,
    CONF_DEVICES,
    CONF_IGNORED_DEVICES,
)
from .coordinator import NetworkScannerConfigEntry

# Device names and MAC addresses identify people's devices; IPs and vendors
# are kept because they're what's needed to debug a scan. A service's host,
# addresses (IPv6 ones can contain the MAC) and details can identify it too.
TO_REDACT = {
    CONF_DEVICES,
    CONF_IGNORED_DEVICES,
    CONF_BLUETOOTH_DEVICES,
    CONF_BLUETOOTH_IGNORED,
    # A kind can be named after what a device calls itself.
    CONF_BLUETOOTH_KINDS,
    "mac",
    "name",
    "hostname",
    "ha_name",
    "host",
    "addresses",
    "details",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    result = coordinator.data
    return {
        "entry": {
            "data": dict(entry.data),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "nmap_version": coordinator.scanner.nmap_version,
        "nmap_arguments": coordinator.scanner.arguments,
        "known_devices": len(coordinator.known_devices),
        "remembered_devices": len(coordinator.memory),
        "inactive_devices": len(coordinator.data.inactive) if coordinator.data else 0,
        "ignored_devices": len(coordinator.ignored),
        "activity_entries": len(coordinator.memory.activity),
        "history_since": (
            coordinator.memory.history_since.isoformat()
            if coordinator.memory.history_since
            else None
        ),
        "bluetooth": (
            {
                "listening": coordinator.bluetooth.listening,
                **coordinator.bluetooth.size,
            }
            if coordinator.bluetooth is not None
            else None
        ),
        "last_update_success": coordinator.last_update_success,
        "last_exception": repr(coordinator.last_exception)
        if coordinator.last_exception
        else None,
        "last_scan": None
        if result is None
        else {
            "finished": result.finished.isoformat(),
            "devices_found": len(result.devices),
            "scanned_devices": len(coordinator.scanned),
            "known_devices_found": sum(
                1
                for device in result.devices
                if device["mac"] in coordinator.known_devices
            ),
            "hosts_without_mac": result.hosts_without_mac,
            "devices": async_redact_data(result.devices, TO_REDACT),
        },
    }
