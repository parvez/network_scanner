"""New-device alerts on phones with the Home Assistant app."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.util import slugify

from .const import CONF_NOTIFY_DEVICES, EVENT_NEW_DEVICE
from .coordinator import NetworkScannerConfigEntry
from .scanner import normalize_mac

_LOGGER = logging.getLogger(__name__)

NOTIFICATION_TITLE = "New device on your network"
INTEGRATION_PAGE = "/config/integrations/integration/network_scanner"
ACTION_PREFIX = "NETWORK_SCANNER_NAME_"
# Fired by the Home Assistant app when a notification action is used.
NOTIFY_ACTION_EVENT = "mobile_app_notification_action"

_MOBILE_APP = "mobile_app"


def alert_tag(entry_id: str, mac: str) -> str:
    """Return the tag that identifies a device's alert, so it can be cleared.

    iOS refuses tags over 64 bytes, so the MAC goes in without colons: that
    keeps entries with older 32-character IDs at 61 bytes.
    """
    return f"network_scanner_{entry_id}_{mac.replace(':', '')}"


def action_id(entry_id: str, mac: str) -> str:
    """Return the Name it action ID for a device's alert."""
    return f"{ACTION_PREFIX}{entry_id}_{mac.replace(':', '')}"


def parse_action_id(action: object) -> tuple[str, str] | None:
    """Return the entry ID and MAC in a Name it action ID, or None if it isn't one."""
    if not isinstance(action, str) or not action.startswith(ACTION_PREFIX):
        return None
    entry_id, separator, mac_digits = action.removeprefix(ACTION_PREFIX).rpartition("_")
    mac = normalize_mac(mac_digits)
    if not separator or not entry_id or mac is None:
        return None
    return entry_id, mac


def alert_message(data: Mapping[str, Any]) -> str:
    """Return the alert text: vendor, hostname and IP, then the MAC."""
    parts = [data["vendor"], data["hostname"], data["ip"]]
    return " · ".join(part for part in parts if part) + "\n" + data["mac"]


def format_duration(seconds: int) -> str:
    """Return a rough duration: minutes under an hour, hours under a day, days."""
    minutes = seconds // 60
    if minutes < 60:
        return f"{max(minutes, 1)} min"
    if (hours := minutes // 60) < 24:
        return f"{hours} h"
    days = hours // 24
    return "1 day" if days == 1 else f"{days} days"


def notify_service_for_device(hass: HomeAssistant, device_id: str) -> str | None:
    """Return the notify action of a phone with the Home Assistant app, if any."""
    # Look the device up from the app's entries rather than reading
    # DeviceEntry.config_entries, which Home Assistant 2026.10 deprecates.
    registry = dr.async_get(hass)
    for app_entry in hass.config_entries.async_entries(_MOBILE_APP):
        if not any(
            device.id == device_id
            for device in dr.async_entries_for_config_entry(
                registry, app_entry.entry_id
            )
        ):
            continue
        if not (device_name := app_entry.data.get("device_name")):
            continue
        service = f"{_MOBILE_APP}_{slugify(device_name)}"
        if hass.services.has_service("notify", service):
            return service
    return None


async def _async_notify_phones(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry, data: dict[str, Any]
) -> None:
    """Send the same notification to every phone chosen for an entry."""
    for device_id in entry.options.get(CONF_NOTIFY_DEVICES, []):
        service = notify_service_for_device(hass, device_id)
        if service is None:
            _LOGGER.debug(
                "Skipping alert for %s: device %s isn't a phone with the app",
                entry.title,
                device_id,
            )
            continue
        try:
            await hass.services.async_call("notify", service, data, blocking=True)
        except HomeAssistantError as err:
            _LOGGER.warning(
                "Couldn't send Network Scanner alert with notify.%s: %s", service, err
            )
        except Exception:
            # One phone's failure must never stop the alerts to the others.
            _LOGGER.exception(
                "Unexpected error sending Network Scanner alert with notify.%s",
                service,
            )


async def async_send_alerts(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry, data: Mapping[str, Any]
) -> None:
    """Tell the chosen phones about a new device, with a Name it reply."""
    mac = data["mac"]
    await _async_notify_phones(
        hass,
        entry,
        {
            "title": NOTIFICATION_TITLE,
            "message": alert_message(data),
            "data": {
                "tag": alert_tag(entry.entry_id, mac),
                "url": INTEGRATION_PAGE,
                "clickAction": INTEGRATION_PAGE,
                "actions": [
                    {
                        "action": action_id(entry.entry_id, mac),
                        "title": "Name it",
                        "behavior": "textInput",
                        "textInputButtonTitle": "Save",
                        "textInputPlaceholder": "Device name",
                    }
                ],
            },
        },
    )


async def async_clear_alerts(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry, mac: str
) -> None:
    """Remove a device's alert from the chosen phones."""
    await _async_notify_phones(
        hass,
        entry,
        {
            "message": "clear_notification",
            "data": {"tag": alert_tag(entry.entry_id, mac)},
        },
    )


@callback
def async_listen_for_new_devices(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> CALLBACK_TYPE:
    """Send alerts for this entry's new devices; return the unsubscribe callback."""

    @callback
    def _is_this_entry(event_data: Mapping[str, Any]) -> bool:
        return event_data.get("config_entry_id") == entry.entry_id

    async def _async_new_device(event: Event) -> None:
        await async_send_alerts(hass, entry, event.data)

    return hass.bus.async_listen(
        EVENT_NEW_DEVICE, _async_new_device, event_filter=_is_this_entry
    )
