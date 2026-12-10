"""Recognizing devices from what Home Assistant already knows about them."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN

# A device's kind, from the domains of its entities: the first match wins.
_KIND_BY_DOMAIN = (
    ("camera", "Camera"),
    ("media_player", "Media player"),
    ("climate", "Thermostat"),
    ("vacuum", "Vacuum"),
    ("lock", "Lock"),
    ("alarm_control_panel", "Alarm"),
    ("cover", "Cover"),
    ("fan", "Fan"),
    ("light", "Light"),
    ("switch", "Switch"),
    ("sensor", "Sensor"),
    ("binary_sensor", "Sensor"),
)


def _is_network_scanners(hass: HomeAssistant, device: Any) -> bool:
    entry = hass.config_entries.async_get_entry(device.config_entry_id)
    return entry is not None and entry.domain == DOMAIN


@callback
def recognize(hass: HomeAssistant, mac: str) -> dict[str, str | None]:
    """Describe the Home Assistant device with this MAC, added by any integration.

    Returns its manufacturer, model, name (as renamed in Home Assistant, if it
    was) and kind; all None when no device has this MAC.
    """
    registry = dr.async_get(hass)
    connections = {(dr.CONNECTION_NETWORK_MAC, mac.lower())}
    device: Any
    if hasattr(registry, "async_get_devices"):
        # Home Assistant 2026.8 and later keep one device per integration, and
        # Network Scanner's own tracker devices carry the MAC too: skip those.
        device = next(
            (
                candidate
                for candidate in registry.async_get_devices(connections=connections)
                if not _is_network_scanners(hass, candidate)
            ),
            None,
        )
    else:
        device = registry.async_get_device(connections=connections)
    if device is None:
        return {"manufacturer": None, "model": None, "ha_name": None, "kind": None}
    domains = {
        entity.domain
        for entity in er.async_entries_for_device(er.async_get(hass), device.id)
    }
    return {
        "manufacturer": device.manufacturer,
        "model": device.model,
        "ha_name": device.name_by_user or device.name,
        "kind": next(
            (kind for domain, kind in _KIND_BY_DOMAIN if domain in domains), None
        ),
    }
