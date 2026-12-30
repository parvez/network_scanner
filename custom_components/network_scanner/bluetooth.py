"""The Bluetooth devices nearby, and what macwho says about them.

Home Assistant's own Bluetooth integration listens all the time, so there is
nothing to scan. This reads what it has heard, for the Bluetooth card and for
the tracking in ``bluetooth_tracking``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field
import time
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.util.hass_dict import HassKey

from . import macwho
from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.components.bluetooth import BluetoothServiceInfoBleak

# Forget answers now and then, because macwho updates its lists once a day.
CACHE_SECONDS = 3600
CACHE_SIZE = 5000
# After a failure, wait before running macwho again.
RETRY_SECONDS = 60
# Several cards can ask at the same time.
REUSE_SECONDS = 2
# Some devices take turns sending different messages, and Home Assistant keeps
# the newest. Go by the last one that macwho knew for this many seconds.
REMEMBER_SECONDS = 120

_BASE_UUID = "-0000-1000-8000-00805f9b34fb"
# How macwho calls the owner of a company ID, and of a service of its own.
# Standard services are named by what they do, not by who made the device.
_OWNERS = ("Bluetooth", "Bluetooth member")


@dataclass
class _State:
    """What macwho has said so far, for all cards and trackers."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    answers: dict[str, dict[str, Any]] = field(default_factory=dict)
    since: float = 0
    failed_at: float | None = None
    # By address and then by company or service: the last known messages.
    known: dict[str, dict[str, tuple[float, list[dict[str, Any]]]]] = field(
        default_factory=dict
    )
    # What kind of address each device has. It never changes.
    types: dict[str, str] = field(default_factory=dict)
    result: dict[str, Any] | None = None
    result_at: float = 0


_STATE: HassKey[_State] = HassKey(f"{DOMAIN}_bluetooth")


def is_listening(hass: HomeAssistant) -> bool:
    """Return whether Home Assistant has a Bluetooth adapter or proxy that works."""
    if "bluetooth" not in hass.config.components:
        return False
    # Only imported when it's set up: it brings libraries that may be missing.
    from homeassistant.components import bluetooth

    return bluetooth.async_scanner_count(hass, connectable=False) > 0


def _heard(hass: HomeAssistant) -> list[BluetoothServiceInfoBleak]:
    if "bluetooth" not in hass.config.components:
        return []
    from homeassistant.components import bluetooth

    return list(bluetooth.async_discovered_service_info(hass, connectable=False))


def is_heard(hass: HomeAssistant, address: str) -> bool:
    """Return whether Home Assistant hears a device now, whatever its address."""
    return any(info.address == address for info in _heard(hass))


def address_type(details: Any) -> str | None:
    """Return "public" or "random", or None if Home Assistant doesn't say.

    A public address is registered to a maker and stays the same. Bluetooth
    adapters say which it is in words, proxies with 0 or 1.
    """
    if not isinstance(details, dict):
        return None
    props = details.get("props")
    if isinstance(props, dict):
        kind = props.get("AddressType")
        return kind if kind in ("public", "random") else None
    return {0: "public", 1: "random"}.get(details.get("address_type"))


def _address_type(
    hass: HomeAssistant, state: _State, info: BluetoothServiceInfoBleak
) -> str | None:
    """Return what kind of address a device has, from any of its messages.

    Home Assistant can hear a message from an adapter in two ways, and only one
    of them says it. So look at what the adapters have too, and remember it.
    """
    kind = address_type(getattr(info.device, "details", None))
    if kind is None and info.address not in state.types:
        from homeassistant.components import bluetooth

        for found in bluetooth.async_scanner_devices_by_address(
            hass, info.address, connectable=False
        ):
            kind = kind or address_type(getattr(found.ble_device, "details", None))
    if kind is not None:
        state.types[info.address] = kind
    return state.types.get(info.address)


@callback
def async_remember_public(hass: HomeAssistant, addresses: Iterable[str]) -> None:
    """Remember public addresses from before a restart."""
    state = hass.data.setdefault(_STATE, _State())
    for address in addresses:
        state.types.setdefault(address, "public")


def _short_id(uuid: str) -> str | None:
    """Return the 4 digits of a standard service, or None for a private one."""
    if uuid.startswith("0000") and uuid.endswith(_BASE_UUID):
        return uuid[4:8].upper()
    return None


def packet(
    manufacturer_data: dict[int, bytes],
    service_data: dict[str, bytes],
    service_uuids: Iterable[str],
) -> str | None:
    """Return what a device sends as one packet for macwho.

    It is a length, a type and data, over and over. Numbers are lowest byte
    first.
    """

    def part(kind: int, number: int, data: bytes = b"") -> bytes:
        body = number.to_bytes(2, "little") + data[:252]
        return bytes([len(body) + 1, kind]) + body

    parts = [part(0xFF, company, data) for company, data in manufacturer_data.items()]
    parts += [
        part(0x16, int(number, 16), data)
        for uuid, data in service_data.items()
        if (number := _short_id(uuid))
    ]
    parts += [
        part(0x03, int(number, 16))
        for uuid in service_uuids
        if (number := _short_id(uuid))
    ]
    return f"packet:{b''.join(parts).hex().upper()}" if parts else None


async def _async_ask(
    hass: HomeAssistant, state: _State, inputs: list[str], now: float
) -> str:
    """Have macwho explain what is new; return whether it can be used."""
    path, status = await hass.async_add_executor_job(
        macwho.for_bluetooth, hass.config.config_dir
    )
    if path is None:
        state.answers.clear()
        return status
    if now - state.since > CACHE_SECONDS or len(state.answers) > CACHE_SIZE:
        state.answers.clear()
        state.since = now
    new = [item for item in dict.fromkeys(inputs) if item not in state.answers]
    if new and (state.failed_at is None or now - state.failed_at > RETRY_SECONDS):
        found = await hass.async_add_executor_job(macwho.look_up, path, new)
        state.failed_at = now if found is None else None
        if found is not None:
            state.answers.update({item: found.get(item, {}) for item in new})
    return status if state.failed_at is None else "failed"


def _messages(
    known: dict[str, tuple[float, list[dict[str, Any]]]],
    latest: list[dict[str, Any]],
    now: float,
) -> list[dict[str, Any]]:
    """Return a device's messages, with remembered ones where the newest says nothing."""
    by_id: dict[str, list[dict[str, Any]]] = {}
    for message in latest:
        by_id.setdefault(message["id"], []).append(message)
    for number, found in by_id.items():
        if any(m["type"] or m["message"] or m["status"] for m in found):
            known[number] = (now, found)
        elif number in known and now - known[number][0] <= REMEMBER_SECONDS:
            by_id[number] = known[number][1]
    return [message for found in by_id.values() for message in found]


def _unique(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(item for item in items if item))


def describe(
    messages: list[dict[str, Any]],
    vendor: str,
    name: str,
    numbers: Iterable[int] = (),
) -> dict[str, Any]:
    """Return what a device is, from macwho's answers and the name it sends.

    ``numbers`` are the company IDs in its messages. They tell kinds apart when
    macwho can't name anybody.
    """
    owners = _unique(m["name"] for m in messages if m["registry"] in _OWNERS)
    services = _unique(m["name"] for m in messages if m["registry"] not in _OWNERS)
    typed = [m for m in messages if m["type"]]
    types = _unique(m["type"] for m in typed)
    # An address can match a company by chance, so it only counts for the kind
    # of device if the messages name nobody.
    companies = owners or _unique([vendor])
    unnamed = [] if types or companies else [f"0x{n:04X}" for n in sorted(numbers)]
    # Devices with the same key are of the same kind. The first part that isn't
    # empty is its name.
    key = [
        name,
        ", ".join(types),
        ", ".join(companies or unnamed),
        "" if types else ", ".join(services),
    ]
    return {
        "types": types,
        # Only one source describes this kind of message.
        "likely": bool(typed) and all(m["confidence"] == "reported" for m in typed),
        "statuses": _unique(m["status"] for m in messages),
        "companies": companies,
        "numbers": unnamed,
        "services": services,
        "group": "|".join(part.replace("|", " ") for part in key),
    }


def _own_name(info: BluetoothServiceInfoBleak) -> str:
    """Return the name a device sends, if it isn't just its address."""
    name = (info.name or "").strip()
    return "" if name.replace("-", ":").upper() == info.address.upper() else name


async def async_nearby(hass: HomeAssistant) -> dict[str, Any]:
    """Return the devices Home Assistant has heard, and whether macwho works."""
    state = hass.data.setdefault(_STATE, _State())
    # One run at a time; the next one then finds most answers saved.
    async with state.lock:
        now = time.monotonic()
        if state.result is not None and now - state.result_at < REUSE_SECONDS:
            return state.result
        infos = _heard(hass)
        packets = {
            info.address: packet(
                info.manufacturer_data, info.service_data, info.service_uuids
            )
            for info in infos
        }
        # Some adapters also give the packet itself, which has more parts.
        raws = {
            info.address: f"packet:{raw.hex().upper()}"
            for info in infos
            if (raw := getattr(info, "raw", None))
        }
        status = await _async_ask(
            hass,
            state,
            [
                item
                for address, sent in packets.items()
                for item in (address, sent, raws.get(address))
                if item
            ],
            now,
        )
        state.known = {address: state.known.get(address, {}) for address in packets}
        if len(state.types) > CACHE_SIZE:
            state.types = {
                address: kind
                for address, kind in state.types.items()
                if kind == "public" or address in packets
            }
        # Home Assistant counts from when the machine started.
        clock = time.time() - time.monotonic()
        devices = []
        for info in infos:
            address = info.address
            name = _own_name(info)
            vendor = state.answers.get(address, {}).get("vendor", "")
            messages = _messages(
                state.known[address],
                state.answers.get(packets[address] or "", {}).get("messages", []),
                now,
            )
            raw = getattr(info, "raw", None)
            kind = _address_type(hass, state, info)
            devices.append(
                {
                    "address": address,
                    "name": name,
                    "address_type": kind,
                    # Following an address that may change makes no sense, so
                    # it has to be known that this one doesn't.
                    "public": kind == "public",
                    "signal": info.rssi,
                    # Bluetooth says -127 if it isn't known.
                    "power": None if info.tx_power == -127 else info.tx_power,
                    "heard": round(min(info.time + clock, time.time()), 1),
                    "source": info.source,
                    "vendor": vendor,
                    "messages": messages,
                    **describe(messages, vendor, name, info.manufacturer_data),
                    "manufacturer_data": {
                        f"0x{company:04X}": data.hex()
                        for company, data in info.manufacturer_data.items()
                    },
                    "service_data": {
                        _short_id(uuid) or uuid: data.hex()
                        for uuid, data in info.service_data.items()
                    },
                    # Services of a maker's own, which are in no list.
                    "private_services": [
                        uuid for uuid in info.service_uuids if not _short_id(uuid)
                    ],
                    "raw": raw.hex() if raw else None,
                    "packet": state.answers.get(raws.get(address, ""), {}).get(
                        "packet", []
                    ),
                }
            )
        state.result = {"macwho": status, "now": time.time(), "devices": devices}
        state.result_at = now
        return state.result


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/bluetooth/nearby"})
@websocket_api.async_response
async def ws_nearby(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell the card what is nearby."""
    connection.send_result(msg["id"], await async_nearby(hass))


@callback
def async_setup_bluetooth(hass: HomeAssistant) -> None:
    """Let the Bluetooth card ask what is nearby."""
    websocket_api.async_register_command(hass, ws_nearby)
