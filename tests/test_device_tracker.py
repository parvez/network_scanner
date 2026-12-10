"""Tests for the presence entities of named devices."""

from __future__ import annotations

from datetime import timedelta
import threading
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.const import STATE_HOME, STATE_NOT_HOME, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.network_scanner.const import CONF_DEVICES, CONF_IP_RANGE, DOMAIN

from .conftest import FakeNmap, rescan, setup_entry
from .test_activity import leave_and_return
from .test_presence import PHONE, PRINTER
from .test_recognition import add_registry_device

TRACKER = "device_tracker.brother_printer"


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


async def test_tracker_unknown_before_first_scan_if_long_unseen(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Without a recent sighting, a tracker waits for the first scan.

    Showing away first and home moments later would mark people as gone after
    every long restart.
    """
    fake_nmap.release = threading.Event()
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(TRACKER).state == STATE_UNAVAILABLE
    fake_nmap.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(TRACKER).state == STATE_HOME


async def test_tracker_attaches_to_registry_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device another integration added with this MAC gets the tracker."""
    device = add_registry_device(hass, PRINTER)
    await setup_entry(hass, config_entry)
    [entity] = trackers(hass, config_entry)
    assert entity.device_id == device.id
    assert hass.states.get(TRACKER).attributes["friendly_name"] == "Brother Printer"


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
    """A device taken out of Known devices no longer lists Network Scanner."""
    device = add_registry_device(hass, PRINTER)
    await setup_entry(hass, config_entry)
    registry = dr.async_get(hass)
    assert config_entry.entry_id in registry.async_get(device.id).config_entries
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_DEVICES: ""}
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    linked = registry.async_get(device.id)
    assert linked is not None
    assert config_entry.entry_id not in linked.config_entries
