"""Config flow for the Network Scanner integration."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial
import ipaddress
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.network import async_get_adapters
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    DeviceFilterSelectorConfig,
    DeviceSelector,
    DeviceSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
from homeassistant.util import dt as dt_util

from .alerts import async_clear_alerts
from .bluetooth_tracking import kind_name, kind_parts, tracks_bluetooth
from .const import (
    CONF_BACK_ALERT_AFTER,
    CONF_BLUETOOTH_DEVICES,
    CONF_BLUETOOTH_IGNORED,
    CONF_BLUETOOTH_KINDS,
    CONF_BLUETOOTH_LOG,
    CONF_BLUETOOTH_TRACKING,
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IGNORED_DEVICES,
    CONF_INACTIVE_AFTER,
    CONF_IP_RANGE,
    CONF_NOTIFY_DEVICES,
    CONF_SCAN_INTERVAL,
    CONF_TRACKERS,
    DEFAULT_BACK_ALERT_AFTER,
    DEFAULT_BLUETOOTH_LOG,
    DEFAULT_INACTIVE_AFTER,
    DEFAULT_IP_RANGE,
    DEFAULT_OPTIONS,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRACKERS,
    DOMAIN,
    MAX_BACK_ALERT_AFTER,
    MAX_INACTIVE_AFTER,
    MAX_SCAN_INTERVAL,
    MIN_INACTIVE_AFTER,
    MIN_SCAN_INTERVAL,
    UNKNOWN_VENDOR,
    inactive_after_seconds,
)
from .coordinator import NetworkScannerConfigEntry
from .memory import RememberedDevice
from .scanner import (
    InvalidArgumentsError,
    InvalidTargetError,
    check_nmap_installed,
    merge_device_names,
    merge_ignored,
    parse_device_list,
    parse_extra_arguments,
    parse_ignored_list,
    parse_targets,
    range_unique_id,
    set_device_name,
    target_addresses,
    validate_device_name,
)
from .texts import format_duration, text

_LOGGER = logging.getLogger(__name__)

# Errors show at most this many bad line numbers.
_MAX_LINES_REPORTED = 10

_IP_RANGE_FIELD = {vol.Required(CONF_IP_RANGE): TextSelector()}
_DEVICES_FIELD = {
    vol.Optional(CONF_DEVICES): TextSelector(TextSelectorConfig(multiline=True))
}

USER_SCHEMA = vol.Schema({**_IP_RANGE_FIELD, **_DEVICES_FIELD})
RECONFIGURE_SCHEMA = vol.Schema(_IP_RANGE_FIELD)


def _seconds_selector(min_seconds: int, max_seconds: int) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=min_seconds,
            max=max_seconds,
            step=1,
            unit_of_measurement="s",
            mode=NumberSelectorMode.BOX,
        )
    )


OPTIONS_SCHEMA = vol.Schema(
    {
        **_DEVICES_FIELD,
        vol.Optional(CONF_IGNORED_DEVICES): TextSelector(
            TextSelectorConfig(multiline=True)
        ),
        vol.Required(
            CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
        ): _seconds_selector(MIN_SCAN_INTERVAL, MAX_SCAN_INTERVAL),
        vol.Required(
            CONF_INACTIVE_AFTER, default=DEFAULT_INACTIVE_AFTER
        ): _seconds_selector(MIN_INACTIVE_AFTER, MAX_INACTIVE_AFTER),
        vol.Optional(CONF_EXTRA_ARGUMENTS): TextSelector(),
        vol.Optional(CONF_NOTIFY_DEVICES): DeviceSelector(
            DeviceSelectorConfig(
                filter=DeviceFilterSelectorConfig(integration="mobile_app"),
                multiple=True,
            )
        ),
        vol.Required(
            CONF_BACK_ALERT_AFTER, default=DEFAULT_BACK_ALERT_AFTER
        ): _seconds_selector(0, MAX_BACK_ALERT_AFTER),
        vol.Required(CONF_TRACKERS, default=DEFAULT_TRACKERS): BooleanSelector(),
    }
)

_DEVICE = "device"
_NAME = "name"
_DEVICES = "devices"


def _settings_values(options: Mapping[str, Any]) -> dict[str, Any]:
    """Return the options as Settings shows them, with defaults filled in."""
    return {
        **options,
        CONF_INACTIVE_AFTER: inactive_after_seconds(options),
        CONF_BACK_ALERT_AFTER: options.get(
            CONF_BACK_ALERT_AFTER, DEFAULT_BACK_ALERT_AFTER
        ),
        CONF_TRACKERS: options.get(CONF_TRACKERS, DEFAULT_TRACKERS),
    }


def device_label(hass: HomeAssistant, device: RememberedDevice) -> str:
    """Describe a remembered device for the lists of unknown devices."""
    age = int((dt_util.utcnow() - device.last_seen).total_seconds())
    seen = text(hass, "seen_ago", duration=format_duration(hass, age))
    vendor = device.vendor
    if vendor == UNKNOWN_VENDOR:
        vendor = text(hass, "unknown_vendor")
    parts = [vendor, device.hostname, device.ip, device.mac, seen]
    return " · ".join(part for part in parts if part)


def _validate_ip_range(
    user_input: dict[str, Any], errors: dict[str, str]
) -> list[str] | None:
    """Return the parsed IP range, or record an error and return None."""
    try:
        return parse_targets(user_input[CONF_IP_RANGE])
    except InvalidTargetError as err:
        errors[CONF_IP_RANGE] = err.reason
        return None


def _validate_ignored(
    user_input: dict[str, Any],
    errors: dict[str, str],
    placeholders: dict[str, str],
    field: str = CONF_IGNORED_DEVICES,
) -> str:
    """Return the ignored devices text, recording an error if any line is invalid."""
    text = user_input.get(field, "")
    _, bad_lines = parse_ignored_list(text)
    if bad_lines:
        errors[field] = "invalid_ignored"
        shown = ", ".join(str(line) for line in bad_lines[:_MAX_LINES_REPORTED])
        if len(bad_lines) > _MAX_LINES_REPORTED:
            shown += ", …"
        placeholders["ignored_lines"] = shown
    return text.strip()


def _validate_devices(
    user_input: dict[str, Any],
    errors: dict[str, str],
    placeholders: dict[str, str],
    field: str = CONF_DEVICES,
) -> str:
    """Return the device list text, recording an error if any line is invalid."""
    text = user_input.get(field, "")
    # Parse before stripping, so line numbers match what the user sees.
    _, bad_lines = parse_device_list(text)
    if bad_lines:
        errors[field] = "invalid_devices"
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

    # Set when a range overlaps another entry: finishes the flow once confirmed.
    _finish: Callable[[], ConfigFlowResult] | None = None
    _overlap_placeholders: dict[str, str] | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a range to scan."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            targets = _validate_ip_range(user_input, errors)
            devices = _validate_devices(user_input, errors, placeholders)
            if targets is not None and not errors:
                await self.async_set_unique_id(range_unique_id(targets))
                self._abort_if_unique_id_configured()
                if not await self.hass.async_add_executor_job(check_nmap_installed):
                    return self.async_abort(reason="nmap_not_found")
                ip_range = " ".join(targets)
                return await self._async_finish_unless_overlapping(
                    targets,
                    partial(
                        self.async_create_entry,
                        title=ip_range,
                        data={CONF_IP_RANGE: ip_range},
                        options={**DEFAULT_OPTIONS, CONF_DEVICES: devices},
                    ),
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
            targets = _validate_ip_range(user_input, errors)
            if targets is not None:
                unique_id = range_unique_id(targets)
                if unique_id != entry.unique_id:
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()
                ip_range = " ".join(targets)
                # Keep a custom title; follow the range if the title is the range.
                title = (
                    ip_range
                    if entry.title == entry.data[CONF_IP_RANGE]
                    else entry.title
                )
                return await self._async_finish_unless_overlapping(
                    targets,
                    partial(
                        self.async_update_reload_and_abort,
                        entry,
                        unique_id=unique_id,
                        title=title,
                        data_updates={CONF_IP_RANGE: ip_range},
                    ),
                    ignore_entry_id=entry.entry_id,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                RECONFIGURE_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def async_step_confirm_overlap(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask before scanning addresses another entry already scans."""
        if user_input is not None and self._finish is not None:
            return self._finish()
        return self.async_show_form(
            step_id="confirm_overlap",
            description_placeholders=self._overlap_placeholders,
        )

    async def _async_finish_unless_overlapping(
        self,
        targets: list[str],
        finish: Callable[[], ConfigFlowResult],
        *,
        ignore_entry_id: str | None = None,
    ) -> ConfigFlowResult:
        """Finish now, or ask first if another entry already scans these addresses.

        Typically someone upgrading from 1.x follows Home Assistant's "set up the
        integration" advice in the YAML notice and adds their network a second
        time, although their entry was already migrated.
        """
        addresses = target_addresses(targets)
        overlapping = []
        for entry in self._async_current_entries(include_ignore=False):
            if entry.entry_id == ignore_entry_id:
                continue
            try:
                existing = parse_targets(entry.data.get(CONF_IP_RANGE, ""))
            except InvalidTargetError:
                continue  # A 1.x range 2.0 can't parse, such as a hostname.
            if not addresses.isdisjoint(target_addresses(existing)):
                overlapping.append(f"{entry.title} ({entry.data[CONF_IP_RANGE]})")

        if not overlapping:
            return finish()
        self._finish = finish
        self._overlap_placeholders = {
            "ip_range": " ".join(targets),
            "entries": ", ".join(overlapping),
        }
        return await self.async_step_confirm_overlap()


class NetworkScannerOptionsFlow(OptionsFlowWithReload):
    """Change the settings, or name or forget devices the scanner has found.

    Saving reloads the entry, which starts a fresh scan with the new settings.
    """

    # The device list the Settings form showed, to keep names saved meanwhile.
    _shown_devices: str | None = None
    # The ignored list it showed, to keep devices ignored meanwhile.
    _shown_ignored: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose what to change."""
        menu = ["settings", "name_device", "forget_devices"]
        if "bluetooth" in self.hass.config.components or tracks_bluetooth(
            self.hass, self.config_entry
        ):
            menu.append("bluetooth")
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the device list, scan interval, nmap arguments, alerts and trackers."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            devices = _validate_devices(user_input, errors, placeholders)
            ignored = _validate_ignored(user_input, errors, placeholders)
            extra_arguments = user_input.get(CONF_EXTRA_ARGUMENTS, "").strip()
            try:
                parse_extra_arguments(extra_arguments)
            except InvalidArgumentsError:
                errors[CONF_EXTRA_ARGUMENTS] = "invalid_arguments"
            if not errors:
                current = self.config_entry.options.get(CONF_DEVICES, "")
                if self._shown_devices is not None:
                    devices = merge_device_names(devices, self._shown_devices, current)
                if self._shown_ignored is not None:
                    ignored = merge_ignored(
                        ignored,
                        self._shown_ignored,
                        self.config_entry.options.get(CONF_IGNORED_DEVICES, ""),
                    )
                return self.async_create_entry(
                    data={
                        # The Bluetooth options have a screen of their own.
                        **self.config_entry.options,
                        CONF_DEVICES: devices,
                        CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                        CONF_INACTIVE_AFTER: int(user_input[CONF_INACTIVE_AFTER]),
                        CONF_EXTRA_ARGUMENTS: extra_arguments,
                        CONF_NOTIFY_DEVICES: user_input.get(CONF_NOTIFY_DEVICES, []),
                        CONF_IGNORED_DEVICES: ignored,
                        CONF_BACK_ALERT_AFTER: int(
                            user_input.get(
                                CONF_BACK_ALERT_AFTER, DEFAULT_BACK_ALERT_AFTER
                            )
                        ),
                        CONF_TRACKERS: bool(
                            user_input.get(CONF_TRACKERS, DEFAULT_TRACKERS)
                        ),
                    }
                )

        if self._shown_devices is None:
            self._shown_devices = self.config_entry.options.get(CONF_DEVICES, "")
        if self._shown_ignored is None:
            self._shown_ignored = self.config_entry.options.get(
                CONF_IGNORED_DEVICES, ""
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA,
                user_input or _settings_values(self.config_entry.options),
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_bluetooth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Turn Bluetooth tracking on or off, and change its lists."""
        options = self.config_entry.options
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            devices = _validate_devices(
                user_input, errors, placeholders, CONF_BLUETOOTH_DEVICES
            )
            ignored = _validate_ignored(
                user_input, errors, placeholders, CONF_BLUETOOTH_IGNORED
            )
            if not errors:
                return self.async_create_entry(
                    data={
                        **options,
                        CONF_BLUETOOTH_TRACKING: user_input[CONF_BLUETOOTH_TRACKING],
                        CONF_BLUETOOTH_LOG: user_input[CONF_BLUETOOTH_LOG],
                        CONF_BLUETOOTH_DEVICES: merge_device_names(
                            devices,
                            self._shown_devices or "",
                            options.get(CONF_BLUETOOTH_DEVICES, ""),
                        ),
                        CONF_BLUETOOTH_IGNORED: merge_ignored(
                            ignored,
                            self._shown_ignored or "",
                            options.get(CONF_BLUETOOTH_IGNORED, ""),
                        ),
                        CONF_BLUETOOTH_KINDS: user_input.get(CONF_BLUETOOTH_KINDS, []),
                    }
                )
        else:
            self._shown_devices = options.get(CONF_BLUETOOTH_DEVICES, "")
            self._shown_ignored = options.get(CONF_BLUETOOTH_IGNORED, "")

        fields: dict[vol.Marker, Any] = {
            vol.Required(CONF_BLUETOOTH_TRACKING, default=False): BooleanSelector(),
            vol.Required(
                CONF_BLUETOOTH_LOG,
                default=options.get(CONF_BLUETOOTH_LOG, DEFAULT_BLUETOOTH_LOG),
            ): BooleanSelector(),
            vol.Optional(CONF_BLUETOOTH_DEVICES): TextSelector(
                TextSelectorConfig(multiline=True)
            ),
            vol.Optional(CONF_BLUETOOTH_IGNORED): TextSelector(
                TextSelectorConfig(multiline=True)
            ),
        }
        if kinds := self._bluetooth_kinds():
            fields[vol.Optional(CONF_BLUETOOTH_KINDS)] = SelectSelector(
                SelectSelectorConfig(
                    options=kinds, multiple=True, mode=SelectSelectorMode.DROPDOWN
                )
            )
        return self.async_show_form(
            step_id="bluetooth",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(fields),
                user_input
                or {
                    **options,
                    CONF_BLUETOOTH_TRACKING: tracks_bluetooth(
                        self.hass, self.config_entry
                    ),
                },
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _bluetooth_kinds(self) -> list[SelectOptionDict]:
        """Return the kinds heard so far and those picked before, to pick from."""
        entry = self.config_entry
        keys = set(entry.options.get(CONF_BLUETOOTH_KINDS, []))
        if (
            entry.state is ConfigEntryState.LOADED
            and (tracking := entry.runtime_data.bluetooth) is not None
        ):
            keys |= {kind["key"] for kind in tracking.kinds}
        labels = {}
        for key in keys:
            if not kind_name(key):
                continue
            parts = kind_parts(key)
            labels[key] = " · ".join(
                part
                for part in (
                    parts["name"],
                    ", ".join(parts["types"]),
                    parts["services"],
                    parts["vendor"],
                )
                if part
            )
        return [
            SelectOptionDict(value=key, label=label)
            for key, label in sorted(labels.items(), key=lambda item: item[1].lower())
        ]

    async def async_step_name_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name one of the unknown devices the scanner has seen."""
        entry = self.config_entry
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="no_unknown_devices")
        coordinator = entry.runtime_data
        unknown = coordinator.memory.unknown_devices(
            coordinator.known_devices.keys()
            | coordinator.ignored
            | coordinator.own_macs
        )
        if not unknown:
            return self.async_abort(reason="no_unknown_devices")

        errors: dict[str, str] = {}
        if user_input is not None:
            name = validate_device_name(user_input[_NAME])
            if name is None:
                errors[_NAME] = "invalid_name"
            else:
                mac = user_input[_DEVICE]
                # Clearing is a courtesy to the phones: don't make saving wait
                # for it. Not an entry task, since the save reloads the entry.
                self.hass.async_create_background_task(
                    async_clear_alerts(self.hass, entry, mac),
                    f"{DOMAIN} clear alert {mac}",
                )
                return self.async_create_entry(
                    data={
                        **entry.options,
                        CONF_DEVICES: set_device_name(
                            entry.options.get(CONF_DEVICES, ""), mac, name
                        ),
                    }
                )

        schema = vol.Schema(
            {
                vol.Required(_DEVICE): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(
                                value=device.mac, label=device_label(self.hass, device)
                            )
                            for device in unknown
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(_NAME): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="name_device",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_forget_devices(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Delete single unknown devices from the scanner's memory."""
        entry = self.config_entry
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="no_devices_to_forget")
        coordinator = entry.runtime_data
        # No limit: the oldest devices are the likeliest to be forgotten.
        unknown = coordinator.memory.unknown_devices(
            coordinator.known_devices.keys()
            | coordinator.ignored
            | coordinator.own_macs,
            limit=None,
        )
        if not unknown:
            return self.async_abort(reason="no_devices_to_forget")

        errors: dict[str, str] = {}
        if user_input is not None:
            if macs := user_input[_DEVICES]:
                await coordinator.async_forget_devices(macs)
                for mac in macs:
                    self.hass.async_create_background_task(
                        async_clear_alerts(self.hass, entry, mac),
                        f"{DOMAIN} clear alert {mac}",
                    )
                # The options are unchanged, so this doesn't reload or rescan.
                return self.async_create_entry(data=dict(entry.options))
            errors[_DEVICES] = "no_devices_picked"

        return self.async_show_form(
            step_id="forget_devices",
            data_schema=vol.Schema(
                {
                    vol.Required(_DEVICES, default=[]): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=device.mac,
                                    label=device_label(self.hass, device),
                                )
                                for device in unknown
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
            errors=errors,
        )
