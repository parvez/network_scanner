"""Memory of the devices each Network Scanner entry has seen."""

from __future__ import annotations

from collections.abc import Container
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, NotRequired, TypedDict

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_INACTIVE_AFTER,
    DOMAIN,
    MAX_NAMEABLE_DEVICES,
    STORAGE_SAVE_DELAY,
    STORAGE_VERSION,
)


class _StoredDevice(TypedDict):
    ip: str
    vendor: str
    hostname: str
    first_seen: str
    last_seen: str
    # Missing in memories saved before 3.1.0.
    online_since: NotRequired[str]


class _StoredData(TypedDict):
    devices: dict[str, _StoredDevice]


@dataclass(frozen=True, slots=True)
class RememberedDevice:
    """A device an entry has seen, as of the last scan that found it."""

    mac: str
    ip: str
    vendor: str
    hostname: str
    first_seen: datetime
    last_seen: datetime
    # When it last came online; None until a scan after 3.1.0 has seen it.
    online_since: datetime | None


def _store(hass: HomeAssistant, entry_id: str) -> Store[_StoredData]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


class DeviceMemory:
    """Every device an entry has seen, kept across restarts.

    A memory that starts without stored devices (a new entry, or the first
    start after updating) treats the first scan that finds devices as what was
    already there: it remembers them without reporting any as new. Until then
    it saves nothing, so a reload can't make it look seeded.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the memory."""
        self._store = _store(hass, entry_id)
        self._devices: dict[str, _StoredDevice] = {}
        self._seeded = False
        self._closed = False

    async def async_load(self) -> None:
        """Load the stored devices."""
        data = await self._store.async_load()
        if data is not None and data["devices"]:
            self._devices = dict(data["devices"])
            self._seeded = True

    def record(
        self,
        devices: list[dict[str, Any]],
        now: datetime,
        inactive_after: timedelta = timedelta(seconds=DEFAULT_INACTIVE_AFTER),
        previous_scan: datetime | None = None,
    ) -> list[str]:
        """Remember the devices a scan found; return the MACs never seen before.

        A device's online_since restarts when it's new, or was already inactive
        at ``previous_scan`` (unseen for longer than ``inactive_after`` by
        then). Without a previous scan (just started), ``now`` is used instead.

        Returns nothing until the memory is seeded by a scan with devices, and
        nothing once the memory is closed.
        """
        if not devices or self._closed:
            return []
        seen_at = now.isoformat()
        new: list[str] = []
        for device in devices:
            mac = device["mac"]
            previous = self._devices.get(mac)
            if previous is None:
                new.append(mac)
            online_since = seen_at
            if (
                previous is not None
                and "online_since" in previous
                and _parse(previous["last_seen"])
                >= (previous_scan or now) - inactive_after
            ):
                online_since = previous["online_since"]
            self._devices[mac] = {
                "ip": device["ip"],
                "vendor": device["vendor"],
                "hostname": device["hostname"],
                "first_seen": previous["first_seen"] if previous else seen_at,
                "last_seen": seen_at,
                "online_since": online_since,
            }
        self._cap_times(now)
        self._store.async_delay_save(self._data, STORAGE_SAVE_DELAY)
        if not self._seeded:
            self._seeded = True
            return []
        return new

    def _cap_times(self, now: datetime) -> None:
        """Bring times later than ``now`` back to ``now``.

        After the clock is corrected backwards, a device that has left would
        otherwise look recently seen until real time caught up.
        """
        seen_at = now.isoformat()
        for stored in self._devices.values():
            for key in ("first_seen", "last_seen", "online_since"):
                if key in stored and _parse(stored[key]) > now:
                    stored[key] = seen_at

    def unknown_devices(
        self, known: Container[str], limit: int = MAX_NAMEABLE_DEVICES
    ) -> list[RememberedDevice]:
        """Return remembered devices not in ``known``, most recently seen first."""
        devices = [
            _remembered(mac, stored)
            for mac, stored in self._devices.items()
            if mac not in known
        ]
        devices.sort(key=lambda device: device.last_seen, reverse=True)
        return devices[:limit]

    def get(self, mac: str) -> RememberedDevice | None:
        """Return a remembered device by MAC, or None if it was never seen."""
        stored = self._devices.get(mac)
        return None if stored is None else _remembered(mac, stored)

    def seen_since(self, cutoff: datetime) -> list[RememberedDevice]:
        """Return devices last seen at or after ``cutoff``, most recent first."""
        devices = [_remembered(mac, stored) for mac, stored in self._devices.items()]
        devices = [device for device in devices if device.last_seen >= cutoff]
        devices.sort(key=lambda device: device.last_seen, reverse=True)
        return devices

    def __contains__(self, mac: object) -> bool:
        """Return whether a MAC has been seen."""
        return mac in self._devices

    def __len__(self) -> int:
        """Return how many devices have been seen."""
        return len(self._devices)

    async def async_save(self) -> None:
        """Write the memory now, replacing any pending delayed write."""
        if self._seeded and not self._closed:
            await self._store.async_save(self._data())

    def close(self) -> None:
        """Stop recording, once the entry is unloaded.

        A scan that was already running (Scan now) can finish after its entry
        unloads. Its results must not reach the memory: the reloaded entry
        has its own, and a late delayed write would overwrite that, or bring
        back the file of a deleted entry.
        """
        self._closed = True

    def _data(self) -> _StoredData:
        return {"devices": dict(self._devices)}


def _remembered(mac: str, stored: _StoredDevice) -> RememberedDevice:
    return RememberedDevice(
        mac=mac,
        ip=stored["ip"],
        vendor=stored["vendor"],
        hostname=stored["hostname"],
        first_seen=_parse(stored["first_seen"]),
        last_seen=_parse(stored["last_seen"]),
        online_since=(
            _parse(stored["online_since"]) if "online_since" in stored else None
        ),
    )


def _parse(value: str) -> datetime:
    parsed = dt_util.parse_datetime(value)
    if parsed is None:  # Only written by this module, so never expected.
        raise ValueError(f"Invalid stored time {value!r}")
    return parsed


async def async_remove_memory(hass: HomeAssistant, entry_id: str) -> None:
    """Delete an entry's stored memory."""
    await _store(hass, entry_id).async_remove()
