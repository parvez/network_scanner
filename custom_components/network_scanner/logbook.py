"""Describe Network Scanner events in the logbook."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.components.logbook import (
    LOGBOOK_ENTRY_MESSAGE,
    LOGBOOK_ENTRY_NAME,
)
from homeassistant.core import Event, HomeAssistant, callback

from .const import (
    DOMAIN,
    EVENT_DEVICE_BACK,
    EVENT_DEVICE_LEFT,
    EVENT_NEW_DEVICE,
    UNKNOWN_DEVICE,
    UNKNOWN_VENDOR,
)
from .texts import format_duration, text


def _label(data: Mapping[str, Any]) -> str:
    """Return the best name for a device: its own, Home Assistant's, its vendor's."""
    name = data.get("name")
    if name and name != UNKNOWN_DEVICE:
        return str(name)
    vendor = data.get("vendor")
    if vendor == UNKNOWN_VENDOR:
        vendor = None
    return str(data.get("ha_name") or vendor or data.get("mac", ""))


def _address(data: Mapping[str, Any]) -> str:
    return f" ({data['ip']})" if data.get("ip") else ""


@callback
def async_describe_events(
    hass: HomeAssistant,
    async_describe_event: Callable[[str, str, Callable[[Event], dict[str, str]]], None],
) -> None:
    """Describe the new, back and left events."""

    @callback
    def _new(event: Event) -> dict[str, str]:
        return {
            LOGBOOK_ENTRY_NAME: _label(event.data),
            LOGBOOK_ENTRY_MESSAGE: text(hass, "logbook_new") + _address(event.data),
        }

    @callback
    def _back(event: Event) -> dict[str, str]:
        return {
            LOGBOOK_ENTRY_NAME: _label(event.data),
            LOGBOOK_ENTRY_MESSAGE: text(
                hass,
                "logbook_back",
                duration=format_duration(hass, event.data["away"]),
            )
            + _address(event.data),
        }

    @callback
    def _left(event: Event) -> dict[str, str]:
        return {
            LOGBOOK_ENTRY_NAME: _label(event.data),
            LOGBOOK_ENTRY_MESSAGE: text(hass, "logbook_left"),
        }

    async_describe_event(DOMAIN, EVENT_NEW_DEVICE, _new)
    async_describe_event(DOMAIN, EVENT_DEVICE_BACK, _back)
    async_describe_event(DOMAIN, EVENT_DEVICE_LEFT, _left)
