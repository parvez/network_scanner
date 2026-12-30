"""Actions for the Network Scanner integration."""

from __future__ import annotations

from collections.abc import Callable

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_MAC,
    ATTR_NAME,
    DOMAIN,
    SERVICE_IGNORE_DEVICE,
    SERVICE_NAME_DEVICE,
)
from .coordinator import NetworkScannerConfigEntry, NetworkScannerCoordinator
from .naming import async_ignore_device, async_name_device
from .scanner import normalize_mac, validate_device_name

NAME_DEVICE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_MAC): cv.string,
        vol.Required(ATTR_NAME): cv.string,
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


IGNORE_DEVICE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_MAC): cv.string,
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


def _error(key: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


def _target_entries(
    hass: HomeAssistant,
    mac: str,
    entry_id: str | None,
    fits: Callable[[NetworkScannerCoordinator, str], bool],
) -> list[NetworkScannerConfigEntry]:
    """Return the entries to name or ignore the device in.

    The given entry; otherwise every entry that ``fits`` says has the device;
    otherwise the only entry.
    """
    loaded: list[NetworkScannerConfigEntry] = hass.config_entries.async_loaded_entries(
        DOMAIN
    )
    if entry_id is not None:
        if entries := [entry for entry in loaded if entry.entry_id == entry_id]:
            return entries
        raise _error("entry_not_found")
    if seen_by := [entry for entry in loaded if fits(entry.runtime_data, mac)]:
        return seen_by
    if len(loaded) == 1:
        return loaded
    raise _error("entry_required")


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def _async_name_device(call: ServiceCall) -> None:
        if (mac := normalize_mac(call.data[ATTR_MAC])) is None:
            raise _error("invalid_mac")
        if (name := validate_device_name(call.data[ATTR_NAME])) is None:
            raise _error("invalid_name")
        for entry in _target_entries(
            hass,
            mac,
            call.data.get(ATTR_CONFIG_ENTRY_ID),
            NetworkScannerCoordinator.can_name,
        ):
            await async_name_device(hass, entry, mac, name)

    hass.services.async_register(
        DOMAIN, SERVICE_NAME_DEVICE, _async_name_device, schema=NAME_DEVICE_SCHEMA
    )

    async def _async_ignore_device(call: ServiceCall) -> None:
        if (mac := normalize_mac(call.data[ATTR_MAC])) is None:
            raise _error("invalid_mac")
        for entry in _target_entries(
            hass,
            mac,
            call.data.get(ATTR_CONFIG_ENTRY_ID),
            NetworkScannerCoordinator.has_seen,
        ):
            await async_ignore_device(hass, entry, mac)

    hass.services.async_register(
        DOMAIN,
        SERVICE_IGNORE_DEVICE,
        _async_ignore_device,
        schema=IGNORE_DEVICE_SCHEMA,
    )
