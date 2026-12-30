"""Following Bluetooth devices over time, unless it's turned off.

A device with a public address keeps it, so it's followed like one on the
network: active or inactive, with its history, and a name if it gets one.

Phones, AirTags and many others change their address regularly. A new address
looks like a new device, so these are only counted, for each kind. Some do keep
their address, and no message says so for sure. So one with a name is followed too.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from datetime import datetime, timedelta
import re
from typing import Any, NotRequired, TypedDict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .bluetooth import async_nearby, async_remember_public, is_heard, is_listening
from .bluetooth_log import BluetoothLog
from .const import (
    CONF_BLUETOOTH_TRACKING,
    DOMAIN,
    MAX_ACTIVITY,
    STATUS_ACTIVE,
    STATUS_INACTIVE,
    STORAGE_SAVE_DELAY,
    STORAGE_VERSION,
    UNKNOWN_DEVICE,
    UPTIME_WINDOW,
)
from .scanner import KnownDevice

UPDATE_INTERVAL = timedelta(seconds=60)
# A device counts as gone after this long without a message. A count also has
# to be different for this long before it's put in the activity.
GONE_AFTER = timedelta(minutes=10)
# An address that changes has been replaced soon after its last message.
COUNT_WINDOW = timedelta(minutes=3)
# Unnamed devices and kinds are mostly passers-by.
FORGET_AFTER = timedelta(days=7)
MAX_DEVICES = 500
MAX_KINDS = 200
MAX_INACTIVE_SHOWN = 100
# Times change with every update. They can wait, to spare the disk.
SAVE_TIMES_DELAY = 900


class _Device(TypedDict):
    own_name: str
    types: list[str]
    likely: bool
    company: str
    # Missing for ones saved before those with another address could be named.
    public: NotRequired[bool]
    first_seen: str
    last_seen: str
    online_since: str
    active: bool
    # Earlier online periods [start, end] from the last 24 hours.
    periods: list[list[str]]


class _Kind(TypedDict):
    count: int
    likely: bool
    last_seen: str
    # The count that the activity shows.
    logged: int


class _Data(TypedDict):
    devices: dict[str, _Device]
    kinds: dict[str, _Kind]
    activity: list[dict[str, Any]]


# Company IDs, where macwho has no name for them.
_NUMBERS = re.compile(r"0x[0-9A-F]{4}(, 0x[0-9A-F]{4})*")


def tracks_bluetooth(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Return whether an entry follows Bluetooth devices, as chosen or by default.

    By default the first entry does, if Home Assistant has an adapter or a
    proxy: every entry would hear the same devices.
    """
    if (chosen := entry.options.get(CONF_BLUETOOTH_TRACKING)) is not None:
        return bool(chosen)
    # Each adapter and proxy is an entry. The integration itself is loaded
    # without any, too.
    if not hass.config_entries.async_entries(
        "bluetooth", include_ignore=False, include_disabled=False
    ):
        return False
    entries = hass.config_entries.async_entries(
        DOMAIN, include_ignore=False, include_disabled=False
    )
    return entries[0].entry_id == entry.entry_id and not any(
        other.options.get(CONF_BLUETOOTH_TRACKING) for other in entries
    )


def kind_parts(key: str) -> dict[str, Any]:
    """Return the name, types and company that a kind's key is made of."""
    name, types, company, services = (key.split("|") + [""] * 4)[:4]
    return {
        "name": name,
        "types": types.split(", ") if types else [],
        "vendor": company,
        "services": services,
    }


def kind_name(key: str) -> str:
    """Return what to call a kind, or an empty text if nothing is known.

    A company's number isn't a name: once macwho works, it's another kind.
    """
    return next(
        (part for part in key.split("|") if part and not _NUMBERS.fullmatch(part)), ""
    )


def _store(hass: HomeAssistant, entry_id: str) -> Store[_Data]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.bluetooth")


def _parse(value: str) -> datetime:
    parsed = dt_util.parse_datetime(value)
    if parsed is None:  # Only written by this module, so never expected.
        raise ValueError(f"Invalid stored time {value!r}")
    return parsed


def _text(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


class BluetoothTracking:
    """The Bluetooth devices an entry follows, kept across restarts."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        known_devices: dict[str, KnownDevice],
        ignored: Collection[str],
        log: BluetoothLog | None = None,
    ) -> None:
        """Initialize the tracking."""
        self._hass = hass
        self.log = log
        self._store = _store(hass, entry_id)
        self.known_devices = known_devices
        self.ignored = set(ignored)
        self._devices: dict[str, _Device] = {}
        self._kinds: dict[str, _Kind] = {}
        self._activity: list[dict[str, Any]] = []
        # The devices heard at first were already there, so they aren't new.
        self._seeded = False
        # Since when it has been listening without a break.
        self._listening_since: datetime | None = None
        # The devices in the counts, by address.
        self._counted: set[str] = set()
        # Since when a kind's count differs from the one in the activity.
        self._differs_since: dict[str, datetime] = {}
        self._save_waits = False
        self._closed = False
        self._stop: CALLBACK_TYPE | None = None
        self._listeners: list[CALLBACK_TYPE] = []

    async def async_load(self) -> None:
        """Load what was heard before."""
        if (data := await self._store.async_load()) is not None:
            # Without its name, a device whose address may change is only counted.
            dropped = {
                address
                for address, stored in data["devices"].items()
                if not stored.get("public", True) and address not in self.known_devices
            }
            self._devices = {
                address: stored
                for address, stored in data["devices"].items()
                if address not in dropped
            }
            self._kinds = dict(data["kinds"])
            self._activity = [
                entry for entry in data["activity"] if entry.get("mac") not in dropped
            ]
            self._seeded = True
            async_remember_public(
                self._hass,
                [
                    address
                    for address, stored in self._devices.items()
                    if stored.get("public", True)
                ],
            )
        if self.log is not None:
            await self.log.async_load()

    @callback
    def async_start(self) -> None:
        """Look at what has been heard every minute."""

        async def _update(now: datetime) -> None:
            await self.async_update()

        self._stop = async_track_time_interval(
            self._hass, _update, UPDATE_INTERVAL, cancel_on_shutdown=True
        )

    async def async_stop(self) -> None:
        """Stop, and save right away for the entry that may be loaded next."""
        if self._stop is not None:
            self._stop()
            self._stop = None
        if self._seeded:
            await self._store.async_save(self._data())
        self._closed = True
        if self.log is not None:
            await self.log.async_stop()

    async def async_update(self) -> None:
        """Take in what has been heard."""
        if not is_listening(self._hass):
            # Nothing can be heard, which doesn't mean that everything has left.
            if self._listening_since is not None:
                self._listening_since = None
                self._differs_since.clear()
                self._notify()
            return
        nearby = await async_nearby(self._hass)
        if self._closed:
            return
        now = dt_util.utcnow()
        known = set(self._devices)
        self.record(nearby["devices"], now)
        if self.log is not None and self._listening_since is not None:
            await self.log.async_record(
                nearby["devices"], now, self._listening_since, known, GONE_AFTER
            )

    def _follows(self, device: dict[str, Any]) -> bool:
        """Return whether a device is followed by itself, rather than counted."""
        return device["public"] or device["address"] in self.known_devices

    @callback
    def record(self, nearby: list[dict[str, Any]], now: datetime) -> None:
        """Update the devices and counts with what is nearby."""
        first = self._listening_since is None
        if self._listening_since is None:
            self._listening_since = now
        happened: list[dict[str, Any]] = []
        for device in nearby:
            heard = min(dt_util.utc_from_timestamp(device["heard"]), now)
            if self._follows(device) and now - heard < GONE_AFTER:
                self._record_device(device, heard, now, first, happened)
        for address, stored in self._devices.items():
            last = min(_parse(stored["last_seen"]), now)
            if stored["active"] and now - max(last, self._listening_since) >= (
                GONE_AFTER
            ):
                stored["active"] = False
                happened.append({"event": "left", "mac": address})
        self._record_counts(nearby, now, happened)
        self._forget_old(now)

        if self._seeded:
            time = _text(now)
            self._add_activity([{"time": time, **entry} for entry in happened])
        else:
            self._seeded = now - self._listening_since >= GONE_AFTER
            for kind in self._kinds.values():
                kind["logged"] = kind["count"]
            self._differs_since.clear()
        self._save(soon=bool(happened))
        self._notify()

    def _record_device(
        self,
        device: dict[str, Any],
        heard: datetime,
        now: datetime,
        first: bool,
        happened: list[dict[str, Any]],
    ) -> None:
        """Remember a device that is followed."""
        address = device["address"]
        company = ", ".join(device["companies"])
        stored = self._devices.get(address)
        if stored is None:
            self._devices[address] = {
                "own_name": device["name"],
                "types": device["types"],
                "likely": device["likely"],
                "company": company,
                "public": device["public"],
                "first_seen": _text(heard),
                "last_seen": _text(heard),
                "online_since": _text(heard),
                "active": True,
                "periods": [],
            }
            # One with another address starts to be followed when it gets a name,
            # which doesn't mean that it's new here.
            if device["public"]:
                happened.append({"event": "new", "mac": address})
            return
        last = min(_parse(stored["last_seen"]), now)
        away = heard - last
        back = not stored["active"] and heard > last
        # Whether a device was there while Home Assistant was off isn't known,
        # so a break in its history isn't reported as coming back.
        if back or (first and stored["active"] and away >= GONE_AFTER):
            stored["periods"].append([stored["online_since"], _text(last)])
            stored["online_since"] = _text(heard)
        if back:
            stored["active"] = True
            happened.append(
                {"event": "back", "mac": address, "away": int(away.total_seconds())}
            )
        stored["last_seen"] = _text(max(heard, last))
        stored["periods"] = [
            period
            for period in stored["periods"]
            if _parse(period[1]) >= now - UPTIME_WINDOW
        ]
        # Not every message says everything, so keep what an earlier one said.
        stored["own_name"] = device["name"] or stored["own_name"]
        if device["types"]:
            stored["types"], stored["likely"] = device["types"], device["likely"]
        stored["company"] = company or stored["company"]
        stored["public"] = device["public"] or stored.get("public", True)

    def _record_counts(
        self,
        nearby: list[dict[str, Any]],
        now: datetime,
        happened: list[dict[str, Any]],
    ) -> None:
        """Count the devices that aren't followed, for each kind."""
        counts: dict[str, int] = {}
        counted: set[str] = set()
        likely: dict[str, bool] = {}
        for device in nearby:
            heard = dt_util.utc_from_timestamp(device["heard"])
            if not self._follows(device) and now - heard < COUNT_WINDOW:
                key = device["group"]
                counted.add(device["address"])
                counts[key] = counts.get(key, 0) + 1
                likely[key] = device["likely"]
        # A device can be counted before its address is known to be public. Then
        # it's followed, and none of its kind has left.
        for device in nearby:
            if device["public"] and device["group"] not in counts:
                self._kinds.pop(device["group"], None)
                self._differs_since.pop(device["group"], None)
        # One that got a name isn't counted any more, but it hasn't left.
        for device in nearby:
            key = device["group"]
            if (
                device["public"]
                or device["address"] not in self._counted & self.known_devices.keys()
                or (named := self._kinds.get(key)) is None
            ):
                continue
            if named["logged"] > counts.get(key, 0):
                named["logged"] -= 1
            if not named["logged"] and key not in counts:
                del self._kinds[key]
                self._differs_since.pop(key, None)
        self._counted = counted
        for key in counts.keys() | self._kinds.keys():
            count = counts.get(key, 0)
            kind = self._kinds.setdefault(
                key, {"count": 0, "likely": False, "last_seen": _text(now), "logged": 0}
            )
            kind["count"] = count
            if count:
                kind["last_seen"] = _text(now)
                kind["likely"] = likely[key]
            if count == kind["logged"]:
                self._differs_since.pop(key, None)
            elif now - self._differs_since.setdefault(key, now) >= GONE_AFTER:
                # Nothing can be said about devices that nothing is known about.
                if kind_name(key):
                    happened.append(
                        {
                            "event": "count",
                            "kind": key,
                            "from": kind["logged"],
                            "to": count,
                        }
                    )
                kind["logged"] = count
                del self._differs_since[key]

    def _forget_old(self, now: datetime) -> None:
        """Forget what hasn't been heard for days, except devices with a name."""
        cutoff = now - FORGET_AFTER

        def keep[T: (_Device, _Kind)](
            items: dict[str, T], limit: int, always: Collection[str]
        ) -> dict[str, T]:
            newest = sorted(
                (key for key in items if key not in always),
                key=lambda key: items[key]["last_seen"],
                reverse=True,
            )[:limit]
            kept = {*always, *newest}
            return {
                key: item
                for key, item in items.items()
                if key in always
                or (key in kept and _parse(item["last_seen"]) >= cutoff)
            }

        self._devices = keep(self._devices, MAX_DEVICES, self.known_devices.keys())
        self._kinds = keep(self._kinds, MAX_KINDS, ())
        for key in self._differs_since.keys() - self._kinds.keys():
            del self._differs_since[key]

    def _add_activity(self, entries: list[dict[str, Any]]) -> None:
        """Add entries. Counts change often, so they have a limit of their own."""
        self._activity = [*entries, *self._activity]
        left = {True: MAX_ACTIVITY, False: MAX_ACTIVITY}
        kept = []
        for entry in self._activity:
            is_count = entry["event"] == "count"
            if left[is_count]:
                left[is_count] -= 1
                kept.append(entry)
        self._activity = kept

    def _save(self, *, soon: bool) -> None:
        if not self._seeded or (self._save_waits and not soon):
            return
        self._save_waits = True
        self._store.async_delay_save(
            self._data, STORAGE_SAVE_DELAY if soon else SAVE_TIMES_DELAY
        )

    @callback
    def _data(self) -> _Data:
        self._save_waits = False
        return {
            "devices": self._devices,
            "kinds": self._kinds,
            "activity": self._activity,
        }

    @property
    def listening(self) -> bool:
        """Return whether the devices nearby are known."""
        return self._listening_since is not None

    def is_ignored(self, address: str) -> bool:
        """Return whether a device is hidden: ignored, and without a name."""
        return address in self.ignored and address not in self.known_devices

    def is_active(self, address: str) -> bool:
        """Return whether a device has been heard recently."""
        stored = self._devices.get(address)
        return stored is not None and stored["active"]

    def _describe(self, address: str) -> dict[str, Any]:
        """Return a device as the cards show it.

        Nothing here changes while a device just stays, so that Home Assistant
        doesn't save a new state every minute.
        """
        known = self.known_devices.get(address)
        stored = self._devices.get(address)
        base = {
            "mac": address,
            "name": known.name if known else UNKNOWN_DEVICE,
            "type": known.type if known else "",
        }
        if stored is None:
            return {
                **base,
                "own_name": "",
                "types": [],
                "likely": False,
                "vendor": "",
                "status": STATUS_INACTIVE,
                "first_seen": None,
                "last_seen": None,
                "online_since": None,
                "online_periods": [],
            }
        active = stored["active"]
        since = stored["online_since"]
        window_start = dt_util.utcnow() - UPTIME_WINDOW
        periods = [
            *stored["periods"],
            [since, since if active else stored["last_seen"]],
        ]
        return {
            **base,
            "own_name": stored["own_name"],
            "types": stored["types"],
            "likely": stored["likely"],
            "vendor": stored["company"],
            "status": STATUS_ACTIVE if active else STATUS_INACTIVE,
            "first_seen": stored["first_seen"],
            "last_seen": None if active else stored["last_seen"],
            "online_since": since if active else None,
            # The last one of an active device is still going on.
            "online_periods": [
                period
                for index, period in enumerate(periods)
                if (active and index == len(periods) - 1)
                or _parse(period[1]) >= window_start
            ],
        }

    @property
    def active(self) -> list[dict[str, Any]]:
        """Return the devices heard recently."""
        return [
            self._describe(address)
            for address, stored in self._devices.items()
            if stored["active"] and not self.is_ignored(address)
        ]

    @property
    def inactive(self) -> list[dict[str, Any]]:
        """Return the other devices, most recently heard first."""
        seen = sorted(
            (
                address
                for address, stored in self._devices.items()
                if not stored["active"] and not self.is_ignored(address)
            ),
            key=lambda address: self._devices[address]["last_seen"],
            reverse=True,
        )
        named = [address for address in seen if address in self.known_devices]
        others = [address for address in seen if address not in self.known_devices]
        shown = {*named, *others[:MAX_INACTIVE_SHOWN]}
        never = [address for address in self.known_devices if address not in self]
        return [
            self._describe(address)
            for address in [*(a for a in seen if a in shown), *never]
        ]

    @property
    def kinds(self) -> list[dict[str, Any]]:
        """Return the kinds of devices that are only counted, with their counts."""
        return [
            {
                "key": key,
                **kind_parts(key),
                "likely": kind["likely"],
                "count": kind["count"],
                "last_seen": None if kind["count"] else kind["last_seen"],
            }
            for key, kind in sorted(self._kinds.items())
            # Ones without a name only say something while they're here.
            if kind["count"] or kind_name(key)
        ]

    def count(self, key: str) -> int:
        """Return how many devices of a kind are nearby."""
        kind = self._kinds.get(key)
        return kind["count"] if kind else 0

    @property
    def activity(self) -> list[dict[str, Any]]:
        """Return recent activity, newest first, with current names."""
        entries = []
        for entry in self._activity:
            if entry["event"] == "count":
                key = entry["kind"]
                kind = self._kinds.get(key)
                entries.append(
                    {
                        "time": entry["time"],
                        "event": "count",
                        **kind_parts(key),
                        "likely": bool(kind and kind["likely"]),
                        "from": entry["from"],
                        "to": entry["to"],
                    }
                )
            elif not self.is_ignored(entry["mac"]):
                device = self._describe(entry["mac"])
                entries.append(
                    {
                        "time": entry["time"],
                        "event": entry["event"],
                        **{
                            key: device[key]
                            for key in (
                                "mac",
                                "name",
                                "type",
                                "own_name",
                                "types",
                                "likely",
                                "vendor",
                            )
                        },
                        "away": entry.get("away"),
                    }
                )
        return entries

    @property
    def size(self) -> dict[str, int]:
        """Return how much is remembered, for diagnostics."""
        return {
            "devices": len(self._devices),
            "active": sum(device["active"] for device in self._devices.values()),
            "kinds": len(self._kinds),
            "activity": len(self._activity),
        }

    def __contains__(self, address: object) -> bool:
        """Return whether a device has been heard."""
        return address in self._devices

    def can_name(self, address: str) -> bool:
        """Return whether a name for this address belongs in the Bluetooth list.

        Any device can have one, also if it was only counted until now.
        """
        return (
            address in self
            or address in self.known_devices
            or is_heard(self._hass, address)
        )

    @callback
    def async_apply(
        self,
        *,
        known_devices: dict[str, KnownDevice] | None = None,
        ignored: Collection[str] | None = None,
    ) -> None:
        """Use new names or a new ignored list now."""
        if known_devices is not None:
            self.known_devices = known_devices
        if ignored is not None:
            self.ignored = set(ignored)
        self._notify()

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> Callable[[], None]:
        """Call ``listener`` after each update."""
        self._listeners.append(listener)

        @callback
        def _remove() -> None:
            self._listeners.remove(listener)

        return _remove

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()


async def async_remove_tracking(hass: HomeAssistant, entry_id: str) -> None:
    """Delete what an entry has heard."""
    await _store(hass, entry_id).async_remove()
