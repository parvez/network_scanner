"""Config flow for the Network Scanner integration."""

from __future__ import annotations

import ipaddress
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.network import async_get_adapters
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IP_RANGE,
    CONF_SCAN_INTERVAL,
    DEFAULT_IP_RANGE,
    DEFAULT_OPTIONS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .coordinator import NetworkScannerConfigEntry
from .scanner import (
    InvalidArgumentsError,
    InvalidTargetError,
    check_nmap_installed,
    parse_device_list,
    parse_extra_arguments,
    parse_targets,
    range_unique_id,
)

_LOGGER = logging.getLogger(__name__)

# Errors show at most this many bad line numbers.
_MAX_LINES_REPORTED = 10

_IP_RANGE_FIELD = {vol.Required(CONF_IP_RANGE): TextSelector()}
_DEVICES_FIELD = {
    vol.Optional(CONF_DEVICES): TextSelector(TextSelectorConfig(multiline=True))
}

USER_SCHEMA = vol.Schema({**_IP_RANGE_FIELD, **_DEVICES_FIELD})
RECONFIGURE_SCHEMA = vol.Schema(_IP_RANGE_FIELD)
OPTIONS_SCHEMA = vol.Schema(
    {
        **_DEVICES_FIELD,
        vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): NumberSelector(
            NumberSelectorConfig(
                min=MIN_SCAN_INTERVAL,
                max=MAX_SCAN_INTERVAL,
                step=1,
                unit_of_measurement="s",
                mode=NumberSelectorMode.BOX,
            )
        ),
        vol.Optional(CONF_EXTRA_ARGUMENTS): TextSelector(),
    }
)


def _validate_ip_range(
    user_input: dict[str, Any], errors: dict[str, str]
) -> tuple[str, str] | None:
    """Return the normalized IP range and its unique ID.

    Records an error and returns None when the range is invalid.
    """
    try:
        targets = parse_targets(user_input[CONF_IP_RANGE])
    except InvalidTargetError as err:
        errors[CONF_IP_RANGE] = err.reason
        return None
    return " ".join(targets), range_unique_id(targets)


def _validate_devices(
    user_input: dict[str, Any], errors: dict[str, str], placeholders: dict[str, str]
) -> str:
    """Return the device list text, recording an error if any line is invalid."""
    text = user_input.get(CONF_DEVICES, "")
    # Parse before stripping, so line numbers match what the user sees.
    _, bad_lines = parse_device_list(text)
    if bad_lines:
        errors[CONF_DEVICES] = "invalid_devices"
        shown = ", ".join(str(line) for line in bad_lines[:_MAX_LINES_REPORTED])
        if len(bad_lines) > _MAX_LINES_REPORTED:
            shown += ", …"
        placeholders["lines"] = shown
    return text.strip()


async def _async_suggest_ip_range(hass: HomeAssistant) -> str:
    """Suggest the subnet of Home Assistant's default network adapter."""
    try:
        adapters = await async_get_adapters(hass)
    except Exception:
        _LOGGER.debug("Could not read network adapters", exc_info=True)
        return DEFAULT_IP_RANGE

    for adapter in adapters:
        if not adapter["enabled"] or not adapter["default"]:
            continue
        for address in adapter["ipv4"]:
            interface = ipaddress.IPv4Interface(
                f"{address['address']}/{address['network_prefix']}"
            )
            if interface.ip.is_loopback or interface.ip.is_link_local:
                continue
            # Suggest at most a /24 so the first scan stays quick.
            prefix = max(interface.network.prefixlen, 24)
            return str(ipaddress.IPv4Interface(f"{interface.ip}/{prefix}").network)
    return DEFAULT_IP_RANGE


class NetworkScannerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up and reconfigure Network Scanner entries."""

    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: NetworkScannerConfigEntry,
    ) -> NetworkScannerOptionsFlow:
        """Return the options flow."""
        return NetworkScannerOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a range to scan."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            validated = _validate_ip_range(user_input, errors)
            devices = _validate_devices(user_input, errors, placeholders)
            if validated is not None and not errors:
                ip_range, unique_id = validated
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                if not await self.hass.async_add_executor_job(check_nmap_installed):
                    return self.async_abort(reason="nmap_not_found")
                return self.async_create_entry(
                    title=ip_range,
                    data={CONF_IP_RANGE: ip_range},
                    options={**DEFAULT_OPTIONS, CONF_DEVICES: devices},
                )

        suggested = user_input or {
            CONF_IP_RANGE: await _async_suggest_ip_range(self.hass)
        }
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the range of an existing entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            validated = _validate_ip_range(user_input, errors)
            if validated is not None:
                ip_range, unique_id = validated
                if unique_id != entry.unique_id:
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()
                # Keep a custom title; follow the range if the title is the range.
                title = (
                    ip_range
                    if entry.title == entry.data[CONF_IP_RANGE]
                    else entry.title
                )
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=unique_id,
                    title=title,
                    data_updates={CONF_IP_RANGE: ip_range},
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                RECONFIGURE_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )


class NetworkScannerOptionsFlow(OptionsFlowWithReload):
    """Change the device list, scan interval and nmap arguments.

    Saving reloads the entry, which starts a fresh scan with the new settings.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            devices = _validate_devices(user_input, errors, placeholders)
            extra_arguments = user_input.get(CONF_EXTRA_ARGUMENTS, "").strip()
            try:
                parse_extra_arguments(extra_arguments)
            except InvalidArgumentsError:
                errors[CONF_EXTRA_ARGUMENTS] = "invalid_arguments"
            if not errors:
                return self.async_create_entry(
                    data={
                        CONF_DEVICES: devices,
                        CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                        CONF_EXTRA_ARGUMENTS: extra_arguments,
                    }
                )

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, user_input or self.config_entry.options
            ),
            errors=errors,
            description_placeholders=placeholders,
        )
