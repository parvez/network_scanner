"""Tests for Network Scanner setup, scanning, entities, repairs and migration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import threading

import nmap
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IP_RANGE,
    CONF_SCAN_INTERVAL,
    DOMAIN,
    EVENT_NEW_DEVICE,
)
from custom_components.network_scanner.coordinator import missing_mac_issue_id
from custom_components.network_scanner.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.network_scanner.scanner import KnownDevice

from .conftest import (
    DEFAULT_HOSTS,
    IP_RANGE,
    NEW_MAC,
    FakeNmap,
    add_new_host,
    host,
    rescan,
    setup_entry,
)

DEVICES_SENSOR = "sensor.network_scanner_devices"
LAST_SCAN_SENSOR = "sensor.network_scanner_last_scan"
SCAN_BUTTON = "button.network_scanner_scan_now"


async def test_setup_and_first_scan(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Setup scans once and exposes the devices like version 1 did."""
    await setup_entry(hass, config_entry)

    assert config_entry.state is ConfigEntryState.LOADED
    assert len(fake_nmap.scans) == 1

    state = hass.states.get(DEVICES_SENSOR)
    # The host without a MAC (Home Assistant's own machine) isn't counted.
    assert state.state == "3"
    assert state.attributes[ATTR_UNIT_OF_MEASUREMENT] == "Devices"
    seen = config_entry.runtime_data.data.finished.isoformat(timespec="seconds")
    # Added in 3.2: on the first scan each device has been online for no time.
    new_fields = {
        "first_seen": seen,
        "in_latest_scan": True,
        "response_time": None,
        "manufacturer": None,
        "model": None,
        "ha_name": None,
        "kind": None,
        "services": [],
        "online_periods": [[seen, seen]],
        "uptime": 100.0,
    }
    # Version 1's keys, plus status and last_seen from 3.0.
    assert state.attributes["devices"] == [
        {
            "ip": "192.168.1.1",
            "mac": "AA:BB:CC:00:00:01",
            "name": "Unknown Device",
            "type": "Unknown Device",
            "vendor": "Router Co",
            "hostname": "router.lan",
            "status": "active",
            "last_seen": seen,
            "online_since": seen,
            **new_fields,
        },
        {
            "ip": "192.168.1.9",
            "mac": "AA:BB:CC:00:00:09",
            "name": "Unknown Device",
            "type": "Unknown Device",
            "vendor": "Unknown",
            "hostname": "",
            "status": "active",
            "last_seen": seen,
            "online_since": seen,
            **new_fields,
        },
        {
            "ip": "192.168.1.10",
            "mac": "BC:14:14:F1:81:1B",
            "name": "Brother Printer",
            "type": "Printer",
            "vendor": "Brother",
            "hostname": "",
            "status": "active",
            "last_seen": seen,
            "online_since": seen,
            **new_fields,
        },
    ]
    assert dt_util.parse_datetime(hass.states.get(LAST_SCAN_SENSOR).state)
    assert hass.states.get(SCAN_BUTTON).state == STATE_UNKNOWN


async def test_startup_does_not_wait_for_scan(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Setup finishes while the first scan is still running."""
    fake_nmap.release = threading.Event()
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(DEVICES_SENSOR).state == STATE_UNKNOWN

    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(DEVICES_SENSOR).state == "3"


async def test_scheduled_scans(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Scans repeat at the configured interval."""
    await setup_entry(hass, config_entry)
    fake_nmap.hosts["192.168.1.50"] = host("192.168.1.50", "AA:BB:CC:00:00:50")

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=901))
    await hass.async_block_till_done(wait_background_tasks=True)

    assert len(fake_nmap.scans) == 2
    assert hass.states.get(DEVICES_SENSOR).state == "4"


async def test_scan_now_button(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Pressing Scan now runs a scan immediately."""
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)

    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: SCAN_BUTTON}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert len(fake_nmap.scans) == 2
    assert hass.states.get(DEVICES_SENSOR).state == "4"


async def test_scan_failure_and_recovery(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A failed scan makes the count unavailable until a scan succeeds again."""
    await setup_entry(hass, config_entry)
    last_scan = hass.states.get(LAST_SCAN_SENSOR).state

    fake_nmap.scan_error = nmap.PortScannerError("nmap failed")
    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: SCAN_BUTTON}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(DEVICES_SENSOR).state == STATE_UNAVAILABLE
    # The last successful scan time stays visible, and you can retry.
    assert hass.states.get(LAST_SCAN_SENSOR).state == last_scan
    assert hass.states.get(SCAN_BUTTON).state != STATE_UNAVAILABLE

    fake_nmap.scan_error = None
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=901))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(DEVICES_SENSOR).state == "3"


async def test_nmap_missing(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Without nmap the entry fails to set up with a clear error."""
    fake_nmap.installed = False
    await setup_entry(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert config_entry.reason.startswith("nmap isn't installed")


async def test_invalid_stored_arguments(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Disallowed arguments that got into storage stop setup instead of running."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_EXTRA_ARGUMENTS: "--script vuln"},
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert fake_nmap.scans == []


async def test_missing_mac_issue(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    issue_registry: ir.IssueRegistry,
) -> None:
    """Hosts without MAC addresses raise a repair issue that clears itself."""
    fake_nmap.hosts = {
        "192.168.1.1": host("192.168.1.1"),
        "192.168.1.2": host("192.168.1.2"),
    }
    await setup_entry(hass, config_entry)
    issue_id = missing_mac_issue_id(config_entry.entry_id)
    issue = issue_registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {"title": IP_RANGE, "count": "2"}
    assert hass.states.get(DEVICES_SENSOR).state == "0"

    fake_nmap.hosts["192.168.1.3"] = host("192.168.1.3", "AA:BB:CC:00:00:03")
    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: SCAN_BUTTON}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert issue_registry.async_get_issue(DOMAIN, issue_id) is None


async def test_missing_mac_issue_removed_with_entry(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    issue_registry: ir.IssueRegistry,
) -> None:
    """Deleting the entry deletes its repair issue."""
    fake_nmap.hosts = {
        "192.168.1.1": host("192.168.1.1"),
        "192.168.1.2": host("192.168.1.2"),
    }
    await setup_entry(hass, config_entry)
    issue_id = missing_mac_issue_id(config_entry.entry_id)
    assert issue_registry.async_get_issue(DOMAIN, issue_id) is not None

    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, issue_id) is None


async def test_unload(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Unloading stops scanning."""
    await setup_entry(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.NOT_LOADED

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=901))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(fake_nmap.scans) == 1


async def test_yaml_is_not_supported(
    hass: HomeAssistant, issue_registry: ir.IssueRegistry
) -> None:
    """A leftover YAML block raises Home Assistant's 'remove YAML' issue."""
    assert await async_setup_component(
        hass, DOMAIN, {DOMAIN: {CONF_IP_RANGE: IP_RANGE}}
    )
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(
        "homeassistant", f"config_entry_only_{DOMAIN}"
    )
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_migrate_v1_entry(
    hass: HomeAssistant, fake_nmap: FakeNmap, entity_registry: er.EntityRegistry
) -> None:
    """A 1.x entry keeps its range, all mappings and its sensor entity."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title="Network Scanner",
        data={
            CONF_IP_RANGE: IP_RANGE,
            "mac_mapping_1": "bc:14:14:f1:81:1b;Brother Printer;Printer",
            "mac_mapping_2": "",
            # Version 1 dropped mappings after a gap above slot 25.
            "mac_mapping_30": "aa:bb:cc:00:00:09;Phone;Mobile",
            "mac_mapping_10": "aa:bb:cc:00:00:01;Router;Network\n",
        },
    )
    entry.add_to_hass(hass)
    legacy_sensor = entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{DOMAIN}_{IP_RANGE}",
        config_entry=entry,
        suggested_object_id="network_scanner",
    )
    assert legacy_sensor.entity_id == "sensor.network_scanner"

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.version == 2
    assert entry.title == "Network Scanner"
    assert entry.unique_id == IP_RANGE
    assert entry.data == {CONF_IP_RANGE: IP_RANGE}
    assert entry.options == {
        CONF_DEVICES: (
            "bc:14:14:f1:81:1b;Brother Printer;Printer\n"
            "aa:bb:cc:00:00:01;Router;Network\n"
            "aa:bb:cc:00:00:09;Phone;Mobile"
        ),
        CONF_SCAN_INTERVAL: 900,
        CONF_EXTRA_ARGUMENTS: "",
    }

    # Same entity ID (so dashboards and history keep working), new unique ID.
    migrated = entity_registry.async_get("sensor.network_scanner")
    assert migrated.unique_id == f"{entry.entry_id}_devices"
    state = hass.states.get("sensor.network_scanner")
    assert state.state == "3"
    names = {device["mac"]: device["name"] for device in state.attributes["devices"]}
    assert names == {
        "AA:BB:CC:00:00:01": "Router",
        "AA:BB:CC:00:00:09": "Phone",
        "BC:14:14:F1:81:1B": "Brother Printer",
    }


async def test_migrate_v1_entry_with_nmap_syntax_range(
    hass: HomeAssistant, fake_nmap: FakeNmap
) -> None:
    """Ranges version 1 accepted but 2.0 doesn't validate still migrate and scan."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title="Network Scanner",
        data={CONF_IP_RANGE: "router.lan 192.168.1.0/24"},
    )
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.version == 2
    assert entry.unique_id is None
    assert fake_nmap.scans[0][0] == "router.lan 192.168.1.0/24"


async def test_migrate_v1_duplicate_ranges(
    hass: HomeAssistant, fake_nmap: FakeNmap
) -> None:
    """Two 1.x entries for the same range both migrate; only one gets the ID."""
    entries = [
        MockConfigEntry(
            domain=DOMAIN,
            version=1,
            title="Network Scanner",
            data={CONF_IP_RANGE: IP_RANGE},
        )
        for _ in range(2)
    ]
    for entry in entries:
        await setup_entry(hass, entry)
    assert [entry.version for entry in entries] == [2, 2]
    assert sorted(str(entry.unique_id) for entry in entries) == [
        "192.168.1.0/24",
        "None",
    ]


async def test_migrate_from_future_version_fails(
    hass: HomeAssistant, fake_nmap: FakeNmap
) -> None:
    """Entries from a newer version aren't touched."""
    entry = MockConfigEntry(
        domain=DOMAIN, version=3, title=IP_RANGE, data={CONF_IP_RANGE: IP_RANGE}
    )
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR


async def test_bad_device_lines_are_skipped_at_runtime(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Stored lines that don't parse (e.g. migrated from 1.x) are logged, not fatal."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_DEVICES: "bc:14:14:f1:81:1b;Brother Printer;Printer\nincomplete",
        },
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.LOADED
    assert "Ignoring device list lines 2" in caplog.text


async def test_diagnostics(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Diagnostics describe the scan without exposing names or MAC addresses."""
    await setup_entry(hass, config_entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)

    assert diagnostics["entry"]["data"] == {CONF_IP_RANGE: IP_RANGE}
    assert diagnostics["entry"]["options"][CONF_DEVICES] == "**REDACTED**"
    assert diagnostics["nmap_version"] == "7.94"
    assert diagnostics["nmap_arguments"] == "-sn"
    assert diagnostics["last_scan"]["devices_found"] == 3
    assert diagnostics["last_scan"]["known_devices_found"] == 1
    assert diagnostics["last_scan"]["hosts_without_mac"] == 1
    first = diagnostics["last_scan"]["devices"][0]
    assert first["mac"] == first["name"] == first["hostname"] == "**REDACTED**"
    assert first["ip"] == "192.168.1.1"
    assert diagnostics["remembered_devices"] == 3
    assert diagnostics["inactive_devices"] == 0


async def test_new_device_event(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device fires one event the first time it's seen, never on the first scan."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    await setup_entry(hass, config_entry)
    assert events == []

    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert [event.data for event in events] == [
        {
            "config_entry_id": config_entry.entry_id,
            "entry_title": IP_RANGE,
            "mac": NEW_MAC,
            "ip": "192.168.1.47",
            "vendor": "Espressif Inc.",
            "hostname": "",
            # Added in 3.2, from Home Assistant's devices.
            "manufacturer": None,
            "model": None,
            "ha_name": None,
        }
    ]

    await rescan(hass, config_entry)
    assert len(events) == 1


async def test_new_known_device_has_no_event(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device named in Known devices before it appears is remembered silently."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_DEVICES: f"{config_entry.options[CONF_DEVICES]}\n{NEW_MAC};Plug",
        },
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert events == []
    assert NEW_MAC in config_entry.runtime_data.memory


async def test_reload_does_not_realert(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A reload right after a new device is seen doesn't report it again."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)

    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(events) == 1
    assert NEW_MAC in config_entry.runtime_data.memory


async def test_unreadable_macs_then_fixed_no_flood(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Scans without MAC addresses don't make every device new once MACs appear."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    fake_nmap.hosts = {
        "192.168.1.1": host("192.168.1.1"),
        "192.168.1.9": host("192.168.1.9"),
    }
    await setup_entry(hass, config_entry)

    fake_nmap.hosts = dict(DEFAULT_HOSTS)
    await rescan(hass, config_entry)
    assert events == []

    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert [event.data["mac"] for event in events] == [NEW_MAC]


async def test_failed_scan_leaves_memory(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A failed scan remembers nothing."""
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    fake_nmap.scan_error = OSError("boom")
    await rescan(hass, config_entry)
    assert NEW_MAC not in config_entry.runtime_data.memory
    assert len(config_entry.runtime_data.memory) == 3


async def test_remove_entry_deletes_memory(
    hass: HomeAssistant,
    hass_storage: dict[str, object],
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
) -> None:
    """Deleting the entry deletes its memory."""
    await setup_entry(hass, config_entry)
    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert f"network_scanner.{config_entry.entry_id}" not in hass_storage


async def test_apply_known_devices_without_rescan(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """New names show up in the device list at once, without another scan."""
    await setup_entry(hass, config_entry)
    scans = len(fake_nmap.scans)

    config_entry.runtime_data.async_apply_known_devices(
        {"AA:BB:CC:00:00:09": KnownDevice("Phone", "")}
    )
    devices = hass.states.get(DEVICES_SENSOR).attributes["devices"]
    by_mac = {device["mac"]: (device["name"], device["type"]) for device in devices}
    assert by_mac["AA:BB:CC:00:00:09"] == ("Phone", "")
    assert by_mac["BC:14:14:F1:81:1B"] == ("Unknown Device", "Unknown Device")
    assert len(fake_nmap.scans) == scans


async def test_reload_before_first_seed_no_flood(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A reload before any MAC was seen doesn't make every device new later."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    fake_nmap.hosts = {
        "192.168.1.1": host("192.168.1.1"),
        "192.168.1.9": host("192.168.1.9"),
    }
    await setup_entry(hass, config_entry)
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    fake_nmap.hosts = dict(DEFAULT_HOSTS)
    await rescan(hass, config_entry)
    assert events == []


async def test_new_mac_on_several_ips_fires_once(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A new device answering on two IP addresses is reported once."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    await setup_entry(hass, config_entry)
    fake_nmap.hosts["192.168.1.47"] = host("192.168.1.47", NEW_MAC, "Espressif Inc.")
    fake_nmap.hosts["192.168.1.48"] = host("192.168.1.48", NEW_MAC, "Espressif Inc.")
    await rescan(hass, config_entry)
    assert [event.data["mac"] for event in events] == [NEW_MAC]


async def _press_scan_now_and_hold(hass: HomeAssistant, fake_nmap: FakeNmap) -> None:
    """Start a Scan now that waits until fake_nmap.release is set."""
    fake_nmap.release = threading.Event()
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.network_scanner_scan_now"},
        blocking=False,
    )
    await asyncio.sleep(0.1)


async def test_reload_during_scan_now_alerts_once(
    hass: HomeAssistant,
    hass_storage: dict[str, object],
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
) -> None:
    """A Scan now still running during a reload doesn't report a device twice."""
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await _press_scan_now_and_hold(hass, fake_nmap)

    reload = hass.async_create_task(
        hass.config_entries.async_reload(config_entry.entry_id)
    )
    await asyncio.sleep(0.2)
    fake_nmap.release.set()
    await reload
    await hass.async_block_till_done(wait_background_tasks=True)

    assert [event.data["mac"] for event in events] == [NEW_MAC]


async def test_delete_during_scan_now_leaves_no_memory(
    hass: HomeAssistant,
    hass_storage: dict[str, object],
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
) -> None:
    """A Scan now finishing after the entry is deleted doesn't write its memory again."""
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await _press_scan_now_and_hold(hass, fake_nmap)

    await hass.config_entries.async_remove(config_entry.entry_id)
    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=5))
    await hass.async_block_till_done(wait_background_tasks=True)

    assert f"network_scanner.{config_entry.entry_id}" not in hass_storage
