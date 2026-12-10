"""Naming devices: adding them to Known devices from any part of the integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback

from .alerts import (
    NOTIFY_ACTION_EVENT,
    async_clear_alerts,
    parse_action_id,
    parse_ignore_action_id,
)
from .const import CONF_DEVICES, CONF_IGNORED_DEVICES, DOMAIN
from .coordinator import NetworkScannerConfigEntry
from .scanner import (
    add_ignored,
    parse_device_list,
    parse_ignored_list,
    set_device_name,
)

_LOGGER = logging.getLogger(__name__)


async def async_name_device(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry, mac: str, name: str
) -> None:
    """Name a device in an entry's Known devices and show the name right away.

    ``mac`` must be normalized and ``name`` valid.
    """
    text = set_device_name(entry.options.get(CONF_DEVICES, ""), mac, name)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_DEVICES: text}
    )
    entry.runtime_data.async_apply_known_devices(parse_device_list(text)[0])
    await async_clear_alerts(hass, entry, mac)


async def async_ignore_device(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry, mac: str
) -> None:
    """Add a device to an entry's ignored devices and hide it right away.

    ``mac`` must be normalized.
    """
    text = add_ignored(entry.options.get(CONF_IGNORED_DEVICES, ""), mac)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_IGNORED_DEVICES: text}
    )
    entry.runtime_data.async_apply_ignored(parse_ignored_list(text)[0])
    await async_clear_alerts(hass, entry, mac)


def _loaded_entry(
    hass: HomeAssistant, entry_id: str
) -> NetworkScannerConfigEntry | None:
    entry = hass.config_entries.async_get_entry(entry_id)
    if (
        entry is None
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
    ):
        _LOGGER.debug(
            "Ignoring an alert action for entry %s, which isn't loaded", entry_id
        )
        return None
    return entry


def clean_reply_name(text: str) -> str:
    """Make a typed reply fit the device list: no ``;`` and a single line."""
    return " ".join(text.replace(";", ",").split())


@callback
def async_setup_reply_listener(hass: HomeAssistant) -> None:
    """Handle Name it replies and Ignore presses, for as long as Home Assistant runs."""

    async def _async_reply(event: Event) -> None:
        action = event.data.get("action")
        if (parsed := parse_ignore_action_id(action)) is not None:
            if (entry := _loaded_entry(hass, parsed[0])) is not None:
                await async_ignore_device(hass, entry, parsed[1])
            return
        if (parsed := parse_action_id(action)) is None:
            return
        entry_id, mac = parsed
        if (entry := _loaded_entry(hass, entry_id)) is None:
            return
        if not (name := clean_reply_name(event.data.get("reply_text") or "")):
            return
        await async_name_device(hass, entry, mac, name)

    hass.bus.async_listen(NOTIFY_ACTION_EVENT, _async_reply)
