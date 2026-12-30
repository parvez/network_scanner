"""Scan scheduling for the Network Scanner integration."""

from __future__ import annotations

import asyncio
from collections.abc import Collection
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

from .bluetooth_tracking import BluetoothTracking
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_DEVICE_BACK,
    EVENT_DEVICE_LEFT,
    EVENT_NEW_DEVICE,
    ISSUE_MISSING_MAC,
    OWN_DEVICE_NAME,
    STATUS_ACTIVE,
    STATUS_INACTIVE,
    UNKNOWN_DEVICE,
    UNKNOWN_VENDOR,
    UPTIME_WINDOW,
    inactive_after_seconds,
)
from .mdns import Service, async_find_services
from .memory import ActivityEntry, DeviceMemory, RememberedDevice
from .own_device import async_own_addresses
from .recognition import recognize
from .scanner import KnownDevice, NmapScanner, ScannedHost

# The fields every device in the lists starts with, as in version 1.
_BASE_KEYS = ("ip", "mac", "name", "type", "vendor", "hostname")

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


def _base(remembered: RememberedDevice) -> dict[str, Any]:
    """Return a remembered device's address details, as a scan describes them."""
    return {
        "mac": remembered.mac,
        "ip": remembered.ip,
        "vendor": remembered.vendor,
        "hostname": remembered.hostname,
    }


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
        ignored: set[str] | None = None,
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
        # Ignored MACs; a device in Known devices is shown even if listed here.
        self.ignored: set[str] = set(ignored or ())
        self.inactive_after = timedelta(seconds=inactive_after_seconds(entry.options))
        # The latest scan's devices, to rebuild the lists when names change.
        self._scanned: list[dict[str, Any]] = []
        # The services each MAC announced, by type and name, with when they were
        # last heard. Not every scan hears them all, so they're kept as long as
        # a device that skips scans is.
        self._services: dict[str, dict[tuple[str, str], tuple[datetime, Service]]] = {}
        # MACs of Home Assistant's own machine, as found at the latest scan.
        self.own_macs: set[str] = set()
        # The last result of a scan that saw MAC addresses, to compare the next
        # one with: a scan that sees none (the network or nmap's access went
        # away) mustn't look like every device leaving.
        self._baseline: ScanResult | None = None
        # Devices last seen before this aren't reported as back: whether they
        # were away while Home Assistant was off isn't known.
        self._started = dt_util.utcnow()
        # Set if the entry follows Bluetooth devices.
        self.bluetooth: BluetoothTracking | None = None

    def has_seen(self, mac: str) -> bool:
        """Return whether a device was on the network, or heard over Bluetooth."""
        return mac in self.memory or (
            self.bluetooth is not None and mac in self.bluetooth
        )

    def can_name(self, mac: str) -> bool:
        """Return whether a device can get a name here.

        That includes Bluetooth devices that are only counted.
        """
        return self.has_seen(mac) or (
            self.bluetooth is not None and self.bluetooth.can_name(mac)
        )

    async def _async_update_data(self) -> ScanResult:
        """Run a scan in the executor and match the results to known devices."""
        listening = asyncio.create_task(async_find_services(self.hass))
        try:
            hosts = await self.hass.async_add_executor_job(self.scanner.scan)
            services = await listening
        except (nmap.PortScannerError, nmap.PortScannerTimeout, OSError) as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="scan_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        finally:
            listening.cancel()

        # nmap lists the machine it runs on without a MAC address; take it from
        # the network interface instead.
        own = await self.async_update_own_addresses()
        devices = [
            self._describe(host, mac)
            for host in hosts
            if (mac := host.mac or own.get(host.ip))
        ]
        without_mac = len(hosts) - len(devices)
        # Only other devices count as seeing the network: Home Assistant's own
        # machine answers even when nothing else can be seen.
        others = [device for device in devices if device["mac"] not in self.own_macs]
        self._update_missing_mac_issue(hosts_found=len(hosts), with_mac=len(others))
        finished = dt_util.utcnow()
        previous = self.data
        before = {device["mac"]: self.memory.get(device["mac"]) for device in devices}
        # Until a scan sees other devices, don't let Home Assistant's own machine
        # fill the memory: the first scan that does is the one remembered
        # without alerts (nmap may not see MAC addresses at first).
        new_macs = self.memory.record(
            devices if others or self.memory.seeded else [],
            finished,
            self.inactive_after,
            previous.finished if previous is not None else None,
        )
        self._record_services(services, devices, finished)
        self._report_new_devices(devices, new_macs)
        self._scanned = devices
        active, inactive = self._build_lists(devices, finished)
        result = ScanResult(
            devices=active,
            hosts_without_mac=without_mac,
            finished=finished,
            inactive=inactive,
        )
        if others:
            self._report_changes(
                self._baseline, devices, active, before, new_macs, finished
            )
            self._baseline = result
        return result

    def _record_services(
        self, services: list[Service], devices: list[dict[str, Any]], now: datetime
    ) -> None:
        """Match announced services to devices by IP address, and drop old ones."""
        mac_by_ip = {device["ip"]: device["mac"] for device in devices}
        heard: dict[tuple[str, str], set[str]] = {}
        for service in services:
            macs = {mac_by_ip[ip] for ip in service.addresses if ip in mac_by_ip}
            for mac in macs:
                self._services.setdefault(mac, {})[service.key] = (now, service)
            if macs:
                heard[service.key] = macs
        for mac, known in list(self._services.items()):
            self._services[mac] = {
                key: (seen, service)
                for key, (seen, service) in known.items()
                # A service that moved to another device isn't on this one now.
                if mac in heard.get(key, {mac}) and now - seen <= self.inactive_after
            }
            if not self._services[mac]:
                del self._services[mac]

    def _services_of(self, mac: str) -> list[dict[str, Any]]:
        """Return the services a device announces, sorted by label and name."""
        services = [
            service.as_dict() for _, service in self._services.get(mac, {}).values()
        ]
        return sorted(services, key=lambda service: (service["label"], service["name"]))

    def _build_lists(
        self, scanned: list[dict[str, Any]], now: datetime
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Return the active and inactive device lists as of the scan at ``now``.

        Active: found by the scan, or last seen within the grace period, so a
        phone that skips a scan doesn't flicker. Inactive: named devices that
        aren't active, most recently seen first, then those never seen.
        Ignored devices are in neither.
        """
        active = [
            {
                **{key: device[key] for key in _BASE_KEYS},
                "status": STATUS_ACTIVE,
                "last_seen": _seen_at(now),
                "online_since": self._online_since(device["mac"], now),
                **self._details(
                    device["mac"],
                    self.memory.get(device["mac"]),
                    STATUS_ACTIVE,
                    now,
                    in_latest_scan=True,
                    response_time=device.get("response_time"),
                ),
            }
            for device in scanned
            if not self.is_ignored(device["mac"])
        ]
        active_macs = {device["mac"] for device in scanned}
        for remembered in self.memory.seen_since(now - self.inactive_after):
            if remembered.mac not in active_macs and not self.is_ignored(
                remembered.mac
            ):
                active_macs.add(remembered.mac)
                active.append(self._remembered_device(remembered, STATUS_ACTIVE, now))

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
                    **self._details(mac, None, STATUS_INACTIVE, now),
                }
            )
        seen.sort(key=lambda device: device.last_seen, reverse=True)
        inactive = [
            self._remembered_device(device, STATUS_INACTIVE, now) for device in seen
        ]
        return active, inactive + never_seen

    def is_ignored(self, mac: str) -> bool:
        """Return whether a device is hidden: ignored, and not in Known devices."""
        return mac in self.ignored and mac not in self.known_devices

    def _details(
        self,
        mac: str,
        remembered: RememberedDevice | None,
        status: str,
        now: datetime,
        *,
        in_latest_scan: bool = False,
        response_time: float | None = None,
    ) -> dict[str, Any]:
        """Return the fields added since 3.2: history, recognition, services."""
        return {
            "first_seen": _seen_at(remembered.first_seen) if remembered else None,
            "in_latest_scan": in_latest_scan,
            "response_time": response_time,
            **recognize(self.hass, mac),
            "services": self._services_of(mac),
            **self._history(remembered, status, now),
        }

    def _history(
        self, remembered: RememberedDevice | None, status: str, now: datetime
    ) -> dict[str, Any]:
        """Return when a device was active in the last 24 hours, and for what %.

        The percentage counts from when the device was first seen, or when the
        memory started keeping periods, if either is less than 24 hours ago.
        """
        if remembered is None:
            return {"online_periods": [], "uptime": None}
        window_start = now - UPTIME_WINDOW
        periods = list(remembered.periods)
        if remembered.online_since is not None:
            end = now if status == STATUS_ACTIVE else remembered.last_seen
            periods.append((remembered.online_since, end))
        shown = [
            (max(start, window_start), min(end, now))
            for start, end in periods
            if end >= window_start and start <= min(end, now)
        ]
        tracked_from = max(
            window_start,
            remembered.first_seen,
            self.memory.history_since or window_start,
        )
        tracked = (now - tracked_from).total_seconds()
        if tracked <= 0:
            uptime = 100.0 if status == STATUS_ACTIVE else 0.0
        else:
            online = sum(
                (end - max(start, tracked_from)).total_seconds()
                for start, end in shown
                if end > tracked_from
            )
            uptime = round(min(100.0, max(0.0, online / tracked * 100)), 1)
        return {
            "online_periods": [
                [_seen_at(start), _seen_at(end)] for start, end in shown
            ],
            "uptime": uptime,
        }

    def _remembered_device(
        self, remembered: RememberedDevice, status: str, now: datetime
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
            **self._details(remembered.mac, remembered, status, now),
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
        if (known := self.known_devices.get(mac)) is not None:
            return known.name, known.type
        if mac in self.own_macs:
            return OWN_DEVICE_NAME, ""
        return UNKNOWN_DEVICE, UNKNOWN_DEVICE

    def _report_new_devices(
        self, devices: list[dict[str, Any]], new_macs: list[str]
    ) -> None:
        """Fire an event for each device seen for the first time that isn't known.

        Ignored devices aren't reported.
        """
        new = set(new_macs) - self.known_devices.keys() - self.ignored - self.own_macs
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
                    **{
                        key: value
                        for key, value in recognize(self.hass, device["mac"]).items()
                        if key != "kind"
                    },
                },
            )

    async def async_update_own_addresses(self) -> dict[str, str]:
        """Look up Home Assistant's own addresses and MACs; return them by IP."""
        own = await async_own_addresses(self.hass)
        self.own_macs = set(own.values())
        return own

    def _report_changes(
        self,
        previous: ScanResult | None,
        scanned: list[dict[str, Any]],
        active: list[dict[str, Any]],
        before: dict[str, RememberedDevice | None],
        new_macs: list[str],
        now: datetime,
    ) -> None:
        """Record activity, and fire events for devices that came back or left.

        Coming back and leaving are judged against the previous scan that saw
        MAC addresses since the entry started, so the first scan after a start
        or reload reports neither: after a long outage everything would look
        like it changed. Devices last seen before the entry started aren't
        reported as back either.
        """
        if self.memory.closed:
            return
        time = _seen_at(now)
        entries: list[ActivityEntry] = []
        reported: set[str] = set()
        for device in scanned:
            mac = device["mac"]
            if (
                mac in new_macs
                and mac not in reported
                and mac not in self.own_macs
                and not self.is_ignored(mac)
            ):
                reported.add(mac)
                entries.append(
                    ActivityEntry(
                        time=time, event="new", mac=mac, ip=device["ip"], away=None
                    )
                )
        if previous is not None:
            was_active = {device["mac"] for device in previous.devices}
            for device in scanned:
                mac = device["mac"]
                remembered = before.get(mac)
                if (
                    remembered is None
                    or remembered.last_seen < self._started
                    or mac in was_active
                    or mac in reported
                    or self.is_ignored(mac)
                ):
                    continue
                reported.add(mac)
                away = max(0, int((now - remembered.last_seen).total_seconds()))
                self.hass.bus.async_fire(
                    EVENT_DEVICE_BACK,
                    {
                        **self._event_identity(device),
                        "away": away,
                        "last_seen": _seen_at(remembered.last_seen),
                    },
                )
                entries.append(
                    ActivityEntry(
                        time=time, event="back", mac=mac, ip=device["ip"], away=away
                    )
                )
            is_active = {device["mac"] for device in active}
            for device in previous.devices:
                mac = device["mac"]
                if mac in is_active or mac in reported or self.is_ignored(mac):
                    continue
                reported.add(mac)
                remembered = self.memory.get(mac)
                self.hass.bus.async_fire(
                    EVENT_DEVICE_LEFT,
                    {
                        **self._event_identity(
                            device if remembered is None else _base(remembered)
                        ),
                        "last_seen": device["last_seen"],
                        "online_since": (
                            _seen_at(remembered.online_since)
                            if remembered is not None and remembered.online_since
                            else None
                        ),
                    },
                )
                entries.append(
                    ActivityEntry(
                        time=time, event="left", mac=mac, ip=device["ip"], away=None
                    )
                )
        self.memory.add_activity(entries)

    def _event_identity(self, device: dict[str, Any]) -> dict[str, Any]:
        """Return the fields that say which device an event is about."""
        name, device_type = self._name_and_type(device["mac"])
        return {
            "config_entry_id": self.config_entry.entry_id,
            "entry_title": self.config_entry.title,
            "mac": device["mac"],
            "ip": device["ip"],
            "name": name,
            "type": device_type,
            "vendor": device["vendor"],
            "hostname": device["hostname"],
            **{
                key: value
                for key, value in recognize(self.hass, device["mac"]).items()
                if key != "kind"
            },
        }

    def activity_entries(self) -> list[dict[str, Any]]:
        """Return recent activity, newest first, with current names.

        Entries for ignored devices are left out.
        """
        entries = []
        for entry in self.memory.activity:
            mac = entry["mac"]
            if self.is_ignored(mac):
                continue
            name, device_type = self._name_and_type(mac)
            remembered = self.memory.get(mac)
            entries.append(
                {
                    "time": entry["time"],
                    "event": entry["event"],
                    "mac": mac,
                    "ip": entry["ip"],
                    "name": name,
                    "type": device_type,
                    "vendor": remembered.vendor if remembered else "",
                    "hostname": remembered.hostname if remembered else "",
                    "away": entry["away"],
                }
            )
        return entries

    async def async_forget_devices(self, macs: Collection[str]) -> None:
        """Delete devices from the memory and the lists now, without scanning again."""
        await self.memory.async_forget(macs)
        for mac in macs:
            self._services.pop(mac, None)
        self._scanned = [
            device for device in self._scanned if device["mac"] not in macs
        ]
        # Nor should the next scan report them as having left.
        if self._baseline is not None:
            self._baseline = replace(
                self._baseline,
                devices=[
                    device
                    for device in self._baseline.devices
                    if device["mac"] not in macs
                ],
            )
        self.async_apply_known_devices(self.known_devices)

    @callback
    def async_apply_ignored(self, ignored: set[str]) -> None:
        """Use a new ignored list now, without scanning again."""
        self.ignored = set(ignored)
        self.async_apply_known_devices(self.known_devices)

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
            "response_time": host.response_time,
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
