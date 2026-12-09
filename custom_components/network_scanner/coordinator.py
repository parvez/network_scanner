"""Scan scheduling for the Network Scanner integration."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import logging
from typing import Any

import nmap

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_NEW_DEVICE,
    ISSUE_MISSING_MAC,
    STATUS_ACTIVE,
    STATUS_INACTIVE,
    UNKNOWN_DEVICE,
    UNKNOWN_VENDOR,
    inactive_after_seconds,
)
from .memory import DeviceMemory, RememberedDevice
from .scanner import KnownDevice, NmapScanner, ScannedHost

_LOGGER = logging.getLogger(__name__)

type NetworkScannerConfigEntry = ConfigEntry[NetworkScannerCoordinator]


@dataclass(frozen=True, slots=True)
class ScanResult:
    """Result of one scan."""

    # Devices on the network now: found by this scan, or seen recently enough.
    devices: list[dict[str, Any]]
    hosts_without_mac: int
    finished: datetime
    # Named devices that aren't active.
    inactive: list[dict[str, Any]]


def _seen_at(moment: datetime) -> str:
    """Format a last-seen time to the second, as timestamp sensors show times."""
    return moment.isoformat(timespec="seconds")


def missing_mac_issue_id(entry_id: str) -> str:
    """Return the repair issue ID used for an entry."""
    return f"{ISSUE_MISSING_MAC}_{entry_id}"


class NetworkScannerCoordinator(DataUpdateCoordinator[ScanResult]):
    """Run nmap on a schedule and share the result with all entities.

    The next scan is scheduled when the previous one finishes, so scans never
    overlap however long they take.
    """

    config_entry: NetworkScannerConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: NetworkScannerConfigEntry,
        scanner: NmapScanner,
        known_devices: dict[str, KnownDevice],
        memory: DeviceMemory,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.scanner = scanner
        self.known_devices = known_devices
        self.memory = memory
        self.inactive_after = timedelta(seconds=inactive_after_seconds(entry.options))
        # The latest scan's devices, to rebuild the lists when names change.
        self._scanned: list[dict[str, Any]] = []

    async def _async_update_data(self) -> ScanResult:
        """Run a scan in the executor and match the results to known devices."""
        try:
            hosts = await self.hass.async_add_executor_job(self.scanner.scan)
        except (nmap.PortScannerError, nmap.PortScannerTimeout, OSError) as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="scan_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        devices = [self._describe(host, host.mac) for host in hosts if host.mac]
        without_mac = len(hosts) - len(devices)
        self._update_missing_mac_issue(hosts_found=len(hosts), with_mac=len(devices))
        finished = dt_util.utcnow()
        previous_scan = self.data.finished if self.data is not None else None
        self._report_new_devices(
            devices,
            self.memory.record(devices, finished, self.inactive_after, previous_scan),
        )
        self._scanned = devices
        active, inactive = self._build_lists(devices, finished)
        return ScanResult(
            devices=active,
            hosts_without_mac=without_mac,
            finished=finished,
            inactive=inactive,
        )

    def _build_lists(
        self, scanned: list[dict[str, Any]], now: datetime
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Return the active and inactive device lists as of the scan at ``now``.

        Active: found by the scan, or last seen within the grace period, so a
        phone that skips a scan doesn't flicker. Inactive: named devices that
        aren't active, most recently seen first, then those never seen.
        """
        active = [
            {
                **device,
                "status": STATUS_ACTIVE,
                "last_seen": _seen_at(now),
                "online_since": self._online_since(device["mac"], now),
            }
            for device in scanned
        ]
        active_macs = {device["mac"] for device in scanned}
        for remembered in self.memory.seen_since(now - self.inactive_after):
            if remembered.mac not in active_macs:
                active_macs.add(remembered.mac)
                active.append(self._remembered_device(remembered, STATUS_ACTIVE))

        seen: list[RememberedDevice] = []
        never_seen: list[dict[str, Any]] = []
        for mac, known in self.known_devices.items():
            if mac in active_macs:
                continue
            if (remembered := self.memory.get(mac)) is not None:
                seen.append(remembered)
                continue
            never_seen.append(
                {
                    "ip": "",
                    "mac": mac,
                    "name": known.name,
                    "type": known.type,
                    "vendor": "",
                    "hostname": "",
                    "status": STATUS_INACTIVE,
                    "last_seen": None,
                    "online_since": None,
                }
            )
        seen.sort(key=lambda device: device.last_seen, reverse=True)
        inactive = [self._remembered_device(device, STATUS_INACTIVE) for device in seen]
        return active, inactive + never_seen

    def _remembered_device(
        self, remembered: RememberedDevice, status: str
    ) -> dict[str, Any]:
        """Describe a device from memory, with its current name."""
        name, device_type = self._name_and_type(remembered.mac)
        return {
            "ip": remembered.ip,
            "mac": remembered.mac,
            "name": name,
            "type": device_type,
            "vendor": remembered.vendor,
            "hostname": remembered.hostname,
            "status": status,
            "last_seen": _seen_at(remembered.last_seen),
            "online_since": (
                _seen_at(remembered.online_since)
                if status == STATUS_ACTIVE and remembered.online_since
                else None
            ),
        }

    def _online_since(self, mac: str, now: datetime) -> str:
        """Return when a device the scan found came online, from memory."""
        remembered = self.memory.get(mac)
        if remembered is None or remembered.online_since is None:
            return _seen_at(now)
        return _seen_at(remembered.online_since)

    @property
    def scanned(self) -> list[dict[str, Any]]:
        """Return the devices the latest scan itself found."""
        return self._scanned

    def _name_and_type(self, mac: str) -> tuple[str, str]:
        """Return a device's name and type from Known devices."""
        if (known := self.known_devices.get(mac)) is None:
            return UNKNOWN_DEVICE, UNKNOWN_DEVICE
        return known.name, known.type

    def _report_new_devices(
        self, devices: list[dict[str, Any]], new_macs: list[str]
    ) -> None:
        """Fire an event for each device seen for the first time that isn't known."""
        new = set(new_macs) - self.known_devices.keys()
        for device in devices:
            if device["mac"] not in new:
                continue
            # A device can answer on several addresses: report it only once.
            new.discard(device["mac"])
            self.hass.bus.async_fire(
                EVENT_NEW_DEVICE,
                {
                    "config_entry_id": self.config_entry.entry_id,
                    "entry_title": self.config_entry.title,
                    "mac": device["mac"],
                    "ip": device["ip"],
                    "vendor": device["vendor"],
                    "hostname": device["hostname"],
                },
            )

    @callback
    def async_apply_known_devices(self, known_devices: dict[str, KnownDevice]) -> None:
        """Use new device names now, without scanning again."""
        self.known_devices = known_devices
        if self.data is None:
            return
        renamed = []
        for device in self._scanned:
            name, device_type = self._name_and_type(device["mac"])
            renamed.append({**device, "name": name, "type": device_type})
        self._scanned = renamed
        active, inactive = self._build_lists(self._scanned, self.data.finished)
        self.data = replace(self.data, devices=active, inactive=inactive)
        self.async_update_listeners()

    def _describe(self, host: ScannedHost, mac: str) -> dict[str, Any]:
        """Return the device dict exposed in the sensor's ``devices`` attribute.

        Keys and defaults match version 1, so existing dashboard cards keep working.
        """
        name, device_type = self._name_and_type(mac)
        return {
            "ip": host.ip,
            "mac": mac,
            "name": name,
            "type": device_type,
            "vendor": host.vendor or UNKNOWN_VENDOR,
            "hostname": host.hostname or "",
        }

    def _update_missing_mac_issue(self, *, hosts_found: int, with_mac: int) -> None:
        """Raise a repair issue when hosts answer but none report a MAC address.

        nmap only sees MAC addresses when it runs as root on the same local
        network. Without them every device would be skipped and the sensor would
        silently show 0.
        """
        issue_id = missing_mac_issue_id(self.config_entry.entry_id)
        # One responding host is usually Home Assistant's own machine, which nmap
        # never reports a MAC for.
        if hosts_found > 1 and with_mac == 0:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_MISSING_MAC,
                translation_placeholders={
                    "title": self.config_entry.title,
                    "count": str(hosts_found),
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
