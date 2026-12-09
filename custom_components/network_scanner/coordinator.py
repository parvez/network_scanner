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
    UNKNOWN_DEVICE,
    UNKNOWN_VENDOR,
)
from .memory import DeviceMemory
from .scanner import KnownDevice, NmapScanner, ScannedHost

_LOGGER = logging.getLogger(__name__)

type NetworkScannerConfigEntry = ConfigEntry[NetworkScannerCoordinator]


@dataclass(frozen=True, slots=True)
class ScanResult:
    """Result of one scan."""

    devices: list[dict[str, Any]]
    hosts_without_mac: int
    finished: datetime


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
        self._report_new_devices(devices, self.memory.record(devices, finished))
        return ScanResult(
            devices=devices, hosts_without_mac=without_mac, finished=finished
        )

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
        devices = []
        for device in self.data.devices:
            known = known_devices.get(device["mac"])
            devices.append(
                {
                    **device,
                    "name": known.name if known else UNKNOWN_DEVICE,
                    "type": known.type if known else UNKNOWN_DEVICE,
                }
            )
        self.data = replace(self.data, devices=devices)
        self.async_update_listeners()

    def _describe(self, host: ScannedHost, mac: str) -> dict[str, Any]:
        """Return the device dict exposed in the sensor's ``devices`` attribute.

        Keys and defaults match version 1, so existing dashboard cards keep working.
        """
        known = self.known_devices.get(mac)
        return {
            "ip": host.ip,
            "mac": mac,
            "name": known.name if known else UNKNOWN_DEVICE,
            "type": known.type if known else UNKNOWN_DEVICE,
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
