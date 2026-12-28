"""The Network Scanner integration."""

from __future__ import annotations

import logging
from typing import Any

import nmap

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import (
    config_validation as cv,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.typing import ConfigType

from .alerts import async_listen_for_new_devices
from .bluetooth import async_setup_bluetooth
from .bluetooth_log import BluetoothLog, async_remove_log, async_setup_log
from .bluetooth_tracking import (
    BluetoothTracking,
    async_remove_tracking,
    tracks_bluetooth,
)
from .cards import async_setup_cards
from .const import (
    CONF_BLUETOOTH_DEVICES,
    CONF_BLUETOOTH_IGNORED,
    CONF_BLUETOOTH_LOG,
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IGNORED_DEVICES,
    CONF_IP_RANGE,
    DEFAULT_BLUETOOTH_LOG,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from .coordinator import (
    NetworkScannerConfigEntry,
    NetworkScannerCoordinator,
    missing_mac_issue_id,
)
from .memory import DeviceMemory, async_remove_memory
from .naming import async_setup_reply_listener
from .scanner import (
    InvalidArgumentsError,
    InvalidTargetError,
    NmapScanner,
    parse_device_list,
    parse_extra_arguments,
    parse_ignored_list,
    parse_targets,
    range_unique_id,
)
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.DEVICE_TRACKER, Platform.SENSOR]

# Configuration is UI-only since 2.0.0. A leftover `network_scanner:` block in
# configuration.yaml makes Home Assistant show a notice instead of being ignored
# silently.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LEGACY_MAPPING_PREFIX = "mac_mapping_"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Network Scanner integration."""
    async_setup_services(hass)
    async_setup_reply_listener(hass)
    async_setup_bluetooth(hass)
    async_setup_log(hass)
    await async_setup_cards(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> bool:
    """Set up Network Scanner from a config entry."""
    try:
        extra_arguments = parse_extra_arguments(
            entry.options.get(CONF_EXTRA_ARGUMENTS, "")
        )
    except InvalidArgumentsError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="invalid_arguments",
            translation_placeholders={"argument": str(err)},
        ) from err

    try:
        # Creating the scanner runs `nmap -V`, which blocks.
        scanner = await hass.async_add_executor_job(
            NmapScanner,
            entry.data[CONF_IP_RANGE],
            extra_arguments,
            hass.config.config_dir,
        )
    except nmap.PortScannerError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="nmap_not_found"
        ) from err

    known_devices, bad_lines = parse_device_list(entry.options.get(CONF_DEVICES, ""))
    if bad_lines:
        _LOGGER.warning(
            "Ignoring device list lines %s for %s; expected 'mac;name;type'",
            ", ".join(str(line) for line in bad_lines),
            entry.title,
        )

    ignored, bad_ignored_lines = parse_ignored_list(
        entry.options.get(CONF_IGNORED_DEVICES, "")
    )
    if bad_ignored_lines:
        _LOGGER.warning(
            "Ignoring ignored-device lines %s for %s; expected a MAC address",
            ", ".join(str(line) for line in bad_ignored_lines),
            entry.title,
        )

    memory = DeviceMemory(hass, entry.entry_id)
    await memory.async_load()

    coordinator = NetworkScannerCoordinator(
        hass, entry, scanner, known_devices, memory, ignored
    )
    # Know Home Assistant's own machine before the first scan finishes, so it
    # isn't offered to name in the meantime.
    await coordinator.async_update_own_addresses()
    keep_log = entry.options.get(CONF_BLUETOOTH_LOG, DEFAULT_BLUETOOTH_LOG)
    if not keep_log:
        await async_remove_log(hass, entry.entry_id)
    if tracks_bluetooth(hass, entry):
        tracking = BluetoothTracking(
            hass,
            entry.entry_id,
            parse_device_list(entry.options.get(CONF_BLUETOOTH_DEVICES, ""))[0],
            parse_ignored_list(entry.options.get(CONF_BLUETOOTH_IGNORED, ""))[0],
            BluetoothLog(hass, entry.entry_id) if keep_log else None,
        )
        await tracking.async_load()
        coordinator.bluetooth = tracking
    entry.runtime_data = coordinator
    entry.async_on_unload(async_listen_for_new_devices(hass, entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if coordinator.bluetooth is not None:
        coordinator.bluetooth.async_start()
        entry.async_create_background_task(
            hass, coordinator.bluetooth.async_update(), f"{DOMAIN} first Bluetooth look"
        )

    # Scan in the background so Home Assistant startup never waits for nmap. The
    # coordinator schedules the next scan when this one finishes.
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), f"{DOMAIN} first scan {entry.entry_id}"
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> bool:
    """Unload a config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    # Write the memory now: a reload would otherwise load it from disk before
    # the delayed save, and report recently seen devices as new again.
    memory = entry.runtime_data.memory
    await memory.async_save()
    memory.close()
    if (tracking := entry.runtime_data.bluetooth) is not None:
        await tracking.async_stop()
    return True


async def async_remove_entry(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> None:
    """Clean up when a config entry is deleted."""
    ir.async_delete_issue(hass, DOMAIN, missing_mac_issue_id(entry.entry_id))
    await async_remove_memory(hass, entry.entry_id)
    await async_remove_tracking(hass, entry.entry_id)
    await async_remove_log(hass, entry.entry_id)


async def async_migrate_entry(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> bool:
    """Migrate config entries created by version 1.x."""
    if entry.version > 2:
        # Created by a newer version of the integration; can't downgrade.
        return False

    if entry.version == 1:
        # The sensor first: it needs the v1 data, and if it fails the entry stays
        # at version 1 and the whole migration is retried on the next start.
        await _async_migrate_v1_sensor(hass, entry)
        _migrate_v1_entry(hass, entry)
        _LOGGER.info("Migrated %s to configuration version 2", entry.title)

    return True


def _legacy_slot(key: str) -> int:
    """Return the number of a ``mac_mapping_N`` key (unnumbered keys sort first)."""
    suffix = key.removeprefix(_LEGACY_MAPPING_PREFIX)
    return int(suffix) if suffix.isdigit() else 0


@callback
def _migrate_v1_entry(hass: HomeAssistant, entry: NetworkScannerConfigEntry) -> None:
    """Move v1 data (ip_range + mac_mapping_N fields) to the v2 layout.

    Every non-empty mac_mapping_N value is kept, in slot order and including
    those after gaps in the numbering, which version 1 silently dropped.
    """
    ip_range = str(entry.data.get(CONF_IP_RANGE, "")).strip()
    mappings = sorted(
        (
            (key, value.strip())
            for key, value in entry.data.items()
            if key.startswith(_LEGACY_MAPPING_PREFIX)
            and isinstance(value, str)
            and value.strip()
        ),
        key=lambda item: _legacy_slot(item[0]),
    )

    updates: dict[str, Any] = {
        "data": {CONF_IP_RANGE: ip_range},
        "options": {
            **DEFAULT_OPTIONS,
            CONF_DEVICES: "\n".join(value for _, value in mappings),
        },
        "version": 2,
    }

    # Version 1 had no unique ID. Add one when the range is valid and not
    # already used by another entry, so the same range can't be added twice.
    try:
        unique_id = range_unique_id(parse_targets(ip_range))
    except InvalidTargetError:
        unique_id = None
    if unique_id and not any(
        other.unique_id == unique_id
        for other in hass.config_entries.async_entries(DOMAIN)
        if other.entry_id != entry.entry_id
    ):
        updates["unique_id"] = unique_id

    hass.config_entries.async_update_entry(entry, **updates)


async def _async_migrate_v1_sensor(
    hass: HomeAssistant, entry: NetworkScannerConfigEntry
) -> None:
    """Keep the v1 sensor's entity ID and history by moving it to the new unique ID."""
    legacy_unique_id = f"{DOMAIN}_{entry.data.get(CONF_IP_RANGE)}"

    @callback
    def _update_unique_id(entity_entry: er.RegistryEntry) -> dict[str, Any] | None:
        if entity_entry.unique_id == legacy_unique_id:
            return {"new_unique_id": f"{entry.entry_id}_devices"}
        return None

    await er.async_migrate_entries(hass, entry.entry_id, _update_unique_id)
