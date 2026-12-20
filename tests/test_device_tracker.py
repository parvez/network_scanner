"""Tests for the presence entities of named devices."""

from __future__ import annotations

from datetime import timedelta
import threading
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import nmap
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.const import (
    MAJOR_VERSION,
    MINOR_VERSION,
    STATE_HOME,
    STATE_NOT_HOME,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import async_get_platforms
from homeassistant.util import dt as dt_util

from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_IP_RANGE,
    CONF_TRACKERS,
    DOMAIN,
)

from .conftest import FakeNmap, rescan, setup_entry
from .test_activity import leave_and_return
from .test_presence import PHONE, PRINTER
from .test_recognition import add_registry_device

TRACKER = "device_tracker.brother_printer"
# From Home Assistant 2026.8 a device belongs to one integration, and a tracker
# gets a Network Scanner device of its own instead of joining another's.
SINGLE_ENTRY_DEVICES = (MAJOR_VERSION, MINOR_VERSION) >= (2026, 8)


def trackers(hass: HomeAssistant, entry: MockConfigEntry) -> list[er.RegistryEntry]:
    """Return an entry's device trackers in the entity registry."""
    return [
        entity
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if entity.domain == "device_tracker"
    ]


async def test_tracker_per_known_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Each named device gets a tracker that's home while it's active."""
    await setup_entry(hass, config_entry)
    state = hass.states.get(TRACKER)
    assert state.state == STATE_HOME
    assert state.attributes["ip"] == "192.168.1.10"
    assert state.attributes["mac"] == PRINTER
    assert state.attributes["source_type"] == "router"
    assert state.attributes["friendly_name"] == "Brother Printer"
    [entity] = trackers(hass, config_entry)
    assert entity.unique_id == f"{config_entry.entry_id}_{PRINTER}"
    assert entity.disabled_by is None


async def test_tracker_home_and_away(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The tracker follows the lists, grace period included."""
    await setup_entry(hass, config_entry)
    states: list[str] = []

    def record(event: Any) -> None:
        if event.data["entity_id"] == TRACKER:
            states.append(event.data["new_state"].state)

    hass.bus.async_listen("state_changed", record)
    await leave_and_return(hass, config_entry, fake_nmap, freezer)
    assert states == [STATE_NOT_HOME, STATE_HOME]
    assert hass.states.get(TRACKER).state == STATE_HOME


async def test_tracker_added_when_named_live(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Naming a device adds its tracker without a reload."""
    await setup_entry(hass, config_entry)
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": PHONE, "name": "Ana's phone"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get("device_tracker.ana_s_phone").state == STATE_HOME

    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": PHONE, "name": "Ana"}, blocking=True
    )
    await hass.async_block_till_done()
    state = hass.states.get("device_tracker.ana_s_phone")
    assert state.attributes["friendly_name"] == "Ana"
    assert len(trackers(hass, config_entry)) == 2


async def test_tracker_removed_when_unnamed(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device taken out of Known devices loses its tracker."""
    await setup_entry(hass, config_entry)
    assert trackers(hass, config_entry)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_DEVICES: ""}
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert trackers(hass, config_entry) == []
    assert hass.states.get(TRACKER) is None


async def test_trackers_for_two_entries_same_mac(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Two networks naming the same device each get their own tracker."""
    await setup_entry(hass, config_entry)
    other = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title="192.168.2.0/24",
        unique_id="192.168.2.0/24",
        data={CONF_IP_RANGE: "192.168.2.0/24"},
        options=dict(config_entry.options),
    )
    await setup_entry(hass, other)
    assert len(trackers(hass, config_entry)) == 1
    assert len(trackers(hass, other)) == 1
    assert hass.states.get("device_tracker.brother_printer_2").state == STATE_HOME


async def test_tracker_before_first_scan_uses_memory(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """Until the first scan finishes, a device seen recently counts as home."""
    seen = (dt_util.utcnow() - timedelta(minutes=5)).isoformat()
    hass_storage[f"{DOMAIN}.{config_entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{config_entry.entry_id}",
        "data": {
            "devices": {
                PRINTER: {
                    "ip": "192.168.1.10",
                    "vendor": "Brother",
                    "hostname": "",
                    "first_seen": seen,
                    "last_seen": seen,
                    "online_since": seen,
                }
            }
        },
    }
    fake_nmap.release = threading.Event()
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(TRACKER).state == STATE_HOME
    assert hass.states.get(TRACKER).attributes["ip"] == "192.168.1.10"
    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


def memory_with(entry: MockConfigEntry, **last_seen: timedelta) -> dict[str, Any]:
    """Return a stored device memory: each MAC (as keyword) last seen this long ago."""
    devices = {}
    for key, ago in last_seen.items():
        seen = (dt_util.utcnow() - ago).isoformat()
        devices[MACS[key]] = {
            "ip": "192.168.1.10",
            "vendor": "Brother",
            "hostname": "",
            "first_seen": seen,
            "last_seen": seen,
            "online_since": seen,
        }
    return {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"devices": devices},
    }


MACS = {"printer": PRINTER, "router": "AA:BB:CC:00:00:01"}


async def start_without_scan(
    hass: HomeAssistant, fake_nmap: FakeNmap, entry: MockConfigEntry
) -> None:
    """Set the entry up with its first scan held open."""
    fake_nmap.release = threading.Event()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_tracker_away_before_first_scan_if_away_at_shutdown(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """A device already away at the last scan before a restart stays away."""
    hass_storage[f"{DOMAIN}.{config_entry.entry_id}"] = memory_with(
        config_entry, printer=timedelta(hours=3), router=timedelta(hours=2)
    )
    await start_without_scan(hass, fake_nmap, config_entry)
    assert hass.states.get(TRACKER).state == STATE_NOT_HOME
    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_tracker_waits_for_scan_after_long_restart(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """A device that was home when Home Assistant stopped long ago waits for the scan.

    Showing away first and home moments later would mark people as gone after
    every long restart.
    """
    hass_storage[f"{DOMAIN}.{config_entry.entry_id}"] = memory_with(
        config_entry, printer=timedelta(hours=2), router=timedelta(hours=2)
    )
    await start_without_scan(hass, fake_nmap, config_entry)
    assert hass.states.get(TRACKER).state == STATE_UNAVAILABLE
    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(TRACKER).state == STATE_HOME


async def test_never_seen_tracker_starts_away(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A named device that was never seen is away until a scan finds it."""
    await start_without_scan(hass, fake_nmap, config_entry)
    assert hass.states.get(TRACKER).state == STATE_NOT_HOME
    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(TRACKER).state == STATE_HOME


async def test_tracker_unavailable_when_first_scan_fails(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """A failed scan makes trackers unavailable, even before any scan succeeded."""
    hass_storage[f"{DOMAIN}.{config_entry.entry_id}"] = memory_with(
        config_entry, printer=timedelta(minutes=5)
    )
    fake_nmap.scan_error = nmap.PortScannerError("boom")
    await setup_entry(hass, config_entry)
    assert hass.states.get(TRACKER).state == STATE_UNAVAILABLE


async def test_tracker_describes_its_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Trackers describe their device by MAC address, as Home Assistant 2026.8+ asks.

    Older versions ignore it and attach the tracker to a device with that MAC.
    """
    await setup_entry(hass, config_entry)
    [platform] = [
        platform
        for platform in async_get_platforms(hass, DOMAIN)
        if platform.domain == "device_tracker"
    ]
    assert platform.entities[TRACKER]._attr_device_info == DeviceInfo(
        connections={(dr.CONNECTION_NETWORK_MAC, PRINTER)}, name="Brother Printer"
    )


async def test_leftover_device_link_removed_on_load(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device 3.2.0 left with no tracker on it is cleaned up at the next start."""
    mac = "AA:BB:CC:00:00:55"
    registry = dr.async_get(hass)
    config_entry.add_to_hass(hass)
    if SINGLE_ENTRY_DEVICES:
        leftover = registry.async_get_or_create(
            config_entry_id=config_entry.entry_id,
            connections={(dr.CONNECTION_NETWORK_MAC, mac)},
            name="Old tracker device",
        )
    else:
        leftover = add_registry_device(hass, mac)
        registry.async_update_device(
            leftover.id, add_config_entry_id=config_entry.entry_id
        )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    ours = {
        device.id
        for device in dr.async_entries_for_config_entry(registry, config_entry.entry_id)
    }
    assert leftover.id not in ours
    service = [
        registry.async_get(device_id)
        for device_id in ours
        if (DOMAIN, config_entry.entry_id) in registry.async_get(device_id).identifiers
    ]
    assert len(service) == 1


async def test_tracker_attaches_to_registry_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device another integration added with this MAC gets the tracker.

    From Home Assistant 2026.8 the tracker gets its own device instead.
    """
    device = add_registry_device(hass, PRINTER)
    await setup_entry(hass, config_entry)
    [entity] = trackers(hass, config_entry)
    if SINGLE_ENTRY_DEVICES:
        own = dr.async_get(hass).async_get(entity.device_id)
        assert own.id != device.id
        assert own.config_entry_id == config_entry.entry_id
        assert own.name == "Brother Printer"
    else:
        assert entity.device_id == device.id
    assert hass.states.get(TRACKER).attributes["friendly_name"] == "Brother Printer"

    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": PRINTER, "name": "Office printer"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(TRACKER).attributes["friendly_name"] == "Office printer"
    renamed = dr.async_get(hass).async_get(entity.device_id)
    if SINGLE_ENTRY_DEVICES:
        assert renamed.name == "Office printer"
    else:
        # Another integration's device keeps its own name.
        assert renamed.name == "shellyplus1pm-a8032ab12345"


async def test_tracker_follows_rescan_after_naming(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A tracker added live keeps updating with later scans."""
    await setup_entry(hass, config_entry)
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": PHONE, "name": "Phone"}, blocking=True
    )
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert hass.states.get("device_tracker.phone").state == STATE_NOT_HOME


async def test_removed_tracker_unlinks_other_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device taken out of Known devices leaves nothing behind.

    Its own tracker device is removed (Home Assistant 2026.8+), or Network
    Scanner is taken off the other integration's device (earlier versions).
    """
    device = add_registry_device(hass, PRINTER)
    await setup_entry(hass, config_entry)
    [entity] = trackers(hass, config_entry)
    tracker_device = entity.device_id
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_DEVICES: ""}
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    registry = dr.async_get(hass)
    assert registry.async_get(device.id) is not None
    if SINGLE_ENTRY_DEVICES:
        assert registry.async_get(tracker_device) is None
    else:
        assert config_entry.entry_id not in registry.async_get(device.id).config_entries


async def setup_without_trackers(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up an entry with Create presence trackers turned off."""
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_TRACKERS: False}
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_no_trackers_when_turned_off(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """With Create presence trackers off, Known devices get no tracker.

    The device lists still name them.
    """
    await setup_without_trackers(hass, config_entry)
    assert trackers(hass, config_entry) == []
    assert hass.states.get(TRACKER) is None
    devices = hass.states.get("sensor.network_scanner_devices").attributes["devices"]
    assert {d["mac"]: d["name"] for d in devices}[PRINTER] == "Brother Printer"


async def test_naming_adds_no_tracker_when_turned_off(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Naming a device while trackers are off doesn't add one."""
    await setup_without_trackers(hass, config_entry)
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": PHONE, "name": "Ana's phone"}, blocking=True
    )
    await hass.async_block_till_done()
    assert trackers(hass, config_entry) == []
    assert hass.states.get("device_tracker.ana_s_phone") is None


async def test_turning_trackers_off_removes_them(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Turning Create presence trackers off leaves no tracker behind.

    Each tracker's own device is removed (Home Assistant 2026.8+), or Network
    Scanner is taken off the other integration's device (earlier versions).
    """
    device = add_registry_device(hass, PRINTER)
    await setup_entry(hass, config_entry)
    [entity] = trackers(hass, config_entry)
    tracker_device = entity.device_id
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_TRACKERS: False}
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert trackers(hass, config_entry) == []
    assert hass.states.get(TRACKER) is None
    registry = dr.async_get(hass)
    assert registry.async_get(device.id) is not None
    if SINGLE_ENTRY_DEVICES:
        assert registry.async_get(tracker_device) is None
    else:
        assert config_entry.entry_id not in registry.async_get(device.id).config_entries
