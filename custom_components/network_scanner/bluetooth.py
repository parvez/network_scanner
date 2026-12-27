"""Names for the Bluetooth card, from macwho if it is installed.

The card gets the broadcasts from Home Assistant's own Bluetooth integration,
live, so there is nothing to scan. Every few seconds it asks here what the new
ones mean.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import re
import time
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.util.hass_dict import HassKey

from . import macwho
from .const import DOMAIN

# An address, or a raw packet as macwho reads it.
_INPUT = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}|packet:(?:[0-9A-F]{2}){2,1024}")

MAX_INPUTS = 500
# Forget answers now and then, because macwho updates its lists once a day.
CACHE_SECONDS = 3600
CACHE_SIZE = 5000
# After a failure, wait before running macwho again.
RETRY_SECONDS = 60


@dataclass
class _Names:
    """What macwho has said so far, for all cards."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    answers: dict[str, dict[str, Any]] = field(default_factory=dict)
    since: float = 0
    failed_at: float | None = None


_NAMES: HassKey[_Names] = HassKey(f"{DOMAIN}_bluetooth_names")


def _input(value: Any) -> str:
    if not isinstance(value, str) or not _INPUT.fullmatch(value):
        raise vol.Invalid("expected an address or a packet")
    return value


async def async_look_up(hass: HomeAssistant, inputs: list[str]) -> dict[str, Any]:
    """Return macwho's answers, and whether macwho can be used."""
    names = hass.data.setdefault(_NAMES, _Names())
    # One run at a time; a second card then finds most answers saved.
    async with names.lock:
        now = time.monotonic()
        path, status = await hass.async_add_executor_job(
            macwho.for_bluetooth, hass.config.config_dir
        )
        if path is None:
            return {"macwho": status, "answers": {}}
        if now - names.since > CACHE_SECONDS or len(names.answers) > CACHE_SIZE:
            names.answers.clear()
            names.since = now
        if new := [item for item in dict.fromkeys(inputs) if item not in names.answers]:
            if names.failed_at is None or now - names.failed_at > RETRY_SECONDS:
                found = await hass.async_add_executor_job(macwho.look_up, path, new)
                names.failed_at = now if found is None else None
                if found is not None:
                    names.answers.update({item: found.get(item, {}) for item in new})
            if names.failed_at is not None:
                status = "failed"
        return {
            "macwho": status,
            "answers": {
                item: names.answers[item] for item in inputs if item in names.answers
            },
        }


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/bluetooth/names",
        vol.Required("inputs"): vol.All([_input], vol.Length(max=MAX_INPUTS)),
    }
)
@websocket_api.async_response
async def ws_names(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell the card what these addresses and packets are."""
    connection.send_result(msg["id"], await async_look_up(hass, msg["inputs"]))


@callback
def async_setup_bluetooth(hass: HomeAssistant) -> None:
    """Let the Bluetooth card ask for names."""
    websocket_api.async_register_command(hass, ws_names)
