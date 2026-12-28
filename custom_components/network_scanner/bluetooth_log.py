"""A record of every Bluetooth address that came and went, with its details.

The activity in ``bluetooth_tracking`` is short, and every user can see it. This
has everything that was known about a device at that moment, also for those whose
address changes, so only administrators can ask for it.

It's a database of its own: thousands of detailed entries are too much to write
again for each new one, as Home Assistant's storage would.
"""

from __future__ import annotations

import asyncio
from collections.abc import Collection, Mapping
from contextlib import closing
from datetime import datetime, timedelta
import json
import logging
from pathlib import Path
import sqlite3
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import STORAGE_DIR

from .const import DOMAIN, UNKNOWN_DEVICE
from .scanner import KnownDevice

_LOGGER = logging.getLogger(__name__)

# Entries kept, however old they are.
MAX_LOG = 5000
MAX_PAGE = 200

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    time REAL NOT NULL,
    event TEXT NOT NULL,
    address TEXT NOT NULL,
    away INTEGER,
    stayed INTEGER,
    text TEXT NOT NULL,
    device TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_address ON events (address);
CREATE TABLE IF NOT EXISTS present (
    address TEXT PRIMARY KEY,
    since REAL NOT NULL,
    device TEXT NOT NULL
);
"""
# Only for working with a device while it's here.
_NOT_SAVED = ("public", "group")
# Not every message says everything, so keep what an earlier one said.
_KEPT = (
    "name",
    "address_type",
    "companies",
    "services",
    "messages",
    "manufacturer_data",
    "service_data",
    "private_services",
    "raw",
    "packet",
)


def log_path(hass: HomeAssistant, entry_id: str) -> Path:
    """Return where an entry's log is."""
    return Path(hass.config.path(STORAGE_DIR, f"{DOMAIN}.{entry_id}.bluetooth_log.db"))


def _open(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(path, timeout=10)
    try:
        database.executescript(_SCHEMA)
    except sqlite3.Error:
        database.close()
        raise
    return database


def _load(path: Path) -> tuple[bool, dict[str, dict[str, Any]]]:
    """Return whether the log is empty, and the devices that were here."""
    with closing(_open(path)) as database:
        empty = database.execute("SELECT 1 FROM events LIMIT 1").fetchone() is None
        present = {
            # When it was last heard isn't saved while it's here.
            address: {
                "since": since,
                "device": {**json.loads(device), "heard": None},
            }
            for address, since, device in database.execute(
                "SELECT address, since, device FROM present"
            )
        }
    return empty, present


def _search_text(device: Mapping[str, Any]) -> str:
    """Return what a search looks through."""
    said = [
        part
        for message in device["messages"]
        for part in (message["name"], message["message"], message["status"])
    ]
    return " ".join(
        [
            device["address"],
            device["name"],
            device["vendor"],
            *device["types"],
            *device["companies"],
            *device["numbers"],
            *device["services"],
            *said,
        ]
    ).lower()


def _save(
    path: Path,
    now: float,
    arrived: list[tuple[str | None, float, dict[str, Any]]],
    left: list[tuple[float, dict[str, Any]]],
) -> None:
    """Add what happened, and drop what is too much."""
    with closing(_open(path)) as database, database:
        rows = []
        for since, device in left:
            heard = device["heard"]
            stayed = None if heard is None else max(0, int(heard - since))
            rows.append(("left", None, stayed, device))
            database.execute(
                "DELETE FROM present WHERE address = ?", (device["address"],)
            )
        for event, since, device in arrived:
            before = database.execute(
                "SELECT device FROM events WHERE address = ? ORDER BY id DESC LIMIT 1",
                (device["address"],),
            ).fetchone()
            last = json.loads(before[0])["heard"] if before else None
            away = None if last is None else max(0, int(since - last))
            rows.append((event or ("back" if before else "new"), away, None, device))
            database.execute(
                "INSERT OR REPLACE INTO present VALUES (?, ?, ?)",
                (device["address"], since, json.dumps(device)),
            )
        database.executemany(
            "INSERT INTO events (time, event, address, away, stayed, text, device)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    now,
                    event,
                    device["address"],
                    away,
                    stayed,
                    _search_text(device),
                    json.dumps(device),
                )
                for event, away, stayed, device in rows
            ],
        )
        database.execute(
            "DELETE FROM events WHERE id <= (SELECT MAX(id) FROM events) - ?",
            (MAX_LOG,),
        )


def _read(
    path: Path,
    limit: int,
    before: int | None,
    search: str,
    named: Collection[str],
    hidden: Collection[str],
) -> tuple[list[dict[str, Any]], bool]:
    """Return entries, newest first, and whether there are older ones.

    ``named`` are the devices whose own name has the text to search for.
    """

    def marks(items: Collection[str]) -> str:
        return ", ".join("?" * len(items))

    where = [f"address NOT IN ({marks(hidden)})"]
    values: list[Any] = [*hidden]
    if before is not None:
        where.append("id < ?")
        values.append(before)
    if search:
        where.append(f"(instr(text, ?) OR address IN ({marks(named)}))")
        values += [search, *named]
    with closing(_open(path)) as database:
        rows = database.execute(
            "SELECT id, time, event, away, stayed, device FROM events"
            f" WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT ?",
            (*values, limit + 1),
        ).fetchall()
    entries = [
        {
            "id": number,
            "time": time,
            "event": event,
            "away": away,
            "stayed": stayed,
            "device": json.loads(device),
        }
        for number, time, event, away, stayed, device in rows[:limit]
    ]
    return entries, len(rows) > limit


def _delete(path: Path) -> None:
    for file in (path, path.with_name(f"{path.name}-journal")):
        file.unlink(missing_ok=True)


async def async_remove_log(hass: HomeAssistant, entry_id: str) -> None:
    """Delete an entry's log."""
    try:
        await hass.async_add_executor_job(_delete, log_path(hass, entry_id))
    except OSError as err:
        _LOGGER.warning("Can't delete the Bluetooth log: %s", err)


class BluetoothLog:
    """The log of one entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the log."""
        self._hass = hass
        self._path = log_path(hass, entry_id)
        self._lock = asyncio.Lock()
        # The devices here now: since when, and the latest about them.
        self._present: dict[str, dict[str, Any]] = {}
        # Devices heard at first were already here.
        self._starting = False
        self._failed = False

    async def async_load(self) -> None:
        """Find out which devices were here."""
        try:
            self._starting, self._present = await self._hass.async_add_executor_job(
                _load, self._path
            )
        except (OSError, sqlite3.Error, ValueError) as err:
            self._fail(err)

    def _fail(self, err: Exception) -> None:
        """Say once that it doesn't work. Tracking goes on without it."""
        if not self._failed:
            _LOGGER.warning("The Bluetooth log %s doesn't work: %s", self._path, err)
        self._failed = True

    async def async_record(
        self,
        nearby: list[dict[str, Any]],
        now: datetime,
        listening_since: datetime,
        known: Collection[str],
        gone_after: timedelta,
    ) -> None:
        """Add the devices that came and went.

        ``known`` are those that were here before, whatever the log says.
        """
        time = now.timestamp()
        limit = gone_after.total_seconds()
        listening = listening_since.timestamp()
        if time - listening >= limit:
            self._starting = False
        arrived: list[tuple[str | None, float, dict[str, Any]]] = []
        for found in nearby:
            heard = min(found["heard"], time)
            if time - heard >= limit:
                continue
            address = found["address"]
            device = {
                key: value for key, value in found.items() if key not in _NOT_SAVED
            }
            device["heard"] = heard
            if (here := self._present.get(address)) is None:
                self._present[address] = {"since": heard, "device": device}
                event = "back" if address in known else None
                arrived.append(("here" if self._starting else event, heard, device))
                continue
            old = here["device"]
            for key in _KEPT:
                device[key] = device[key] or old[key]
            if not device["types"]:
                device["types"], device["likely"] = old["types"], old["likely"]
            here["device"] = device
        left = [
            (here["since"], here["device"])
            for here in self._present.values()
            if time - max(here["device"]["heard"] or 0, listening) >= limit
        ]
        for _, device in left:
            del self._present[device["address"]]
        if not arrived and not left:
            return
        async with self._lock:
            try:
                await self._hass.async_add_executor_job(
                    _save, self._path, time, arrived, left
                )
            except (OSError, sqlite3.Error, ValueError) as err:
                self._fail(err)
            else:
                self._failed = False

    async def async_stop(self) -> None:
        """Wait until everything is written, for the entry that may be loaded next."""
        async with self._lock:
            pass

    async def async_read(
        self,
        known_devices: Mapping[str, KnownDevice],
        ignored: Collection[str],
        limit: int,
        before: int | None = None,
        search: str = "",
    ) -> dict[str, Any]:
        """Return entries with the devices' current names."""
        search = search.strip().lower()
        named = [
            address
            for address, known in known_devices.items()
            if search in f"{known.name} {known.type}".lower()
        ]
        hidden = [address for address in ignored if address not in known_devices]
        entries, more = await self._hass.async_add_executor_job(
            _read, self._path, limit, before, search, named, hidden
        )
        for entry in entries:
            known = known_devices.get(entry["device"]["address"])
            entry["name"] = known.name if known else UNKNOWN_DEVICE
            entry["type"] = known.type if known else ""
        return {"on": True, "entries": entries, "more": more}


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/bluetooth/log",
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=MAX_PAGE)),
        vol.Optional("before"): int,
        vol.Optional("search", default=""): vol.All(str, vol.Length(max=100)),
    }
)
@websocket_api.async_response
async def ws_log(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Give the activity card a part of the log."""
    # If several entries track Bluetooth, they hear the same devices.
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        tracking = entry.runtime_data.bluetooth
        if tracking is None or tracking.log is None:
            continue
        try:
            result = await tracking.log.async_read(
                tracking.known_devices,
                tracking.ignored,
                msg["limit"],
                msg.get("before"),
                msg["search"],
            )
        except (OSError, sqlite3.Error, ValueError) as err:
            connection.send_error(msg["id"], "log_failed", str(err))
            return
        connection.send_result(msg["id"], result)
        return
    connection.send_result(msg["id"], {"on": False, "entries": [], "more": False})


@callback
def async_setup_log(hass: HomeAssistant) -> None:
    """Let the activity card ask for the log."""
    websocket_api.async_register_command(hass, ws_log)
