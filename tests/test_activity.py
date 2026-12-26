"""Tests for back and left events, the activity sensor and the logbook."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from homeassistant.core import Event, HomeAssistant

from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_IGNORED_DEVICES,
    DOMAIN,
    EVENT_DEVICE_BACK,
    EVENT_DEVICE_LEFT,
    EVENT_NEW_DEVICE,
)
from custom_components.network_scanner.logbook import async_describe_events
from custom_components.network_scanner.texts import format_duration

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
from .test_presence import PHONE, PRINTER, SPARE, setup_with_options

ACTIVITY_SENSOR = "sensor.network_scanner_last_activity"
PRINTER_IP = "192.168.1.10"


def iso(moment: Any) -> str:
    """Format a time the way the integration shows it."""
    return moment.isoformat(timespec="seconds")


async def leave_and_return(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    fake_nmap: FakeNmap,
    freezer: FrozenDateTimeFactory,
    away: timedelta = timedelta(minutes=31),
    back_after: timedelta = timedelta(minutes=30),
) -> None:
    """Take the printer off the network, scan, bring it back later and scan."""
    del fake_nmap.hosts[PRINTER_IP]
    freezer.tick(away)
    await rescan(hass, entry)
    fake_nmap.hosts[PRINTER_IP] = DEFAULT_HOSTS[PRINTER_IP]
    freezer.tick(back_after)
    await rescan(hass, entry)


async def test_back_event_after_inactive(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device found again after being inactive is reported with its time away."""
    await setup_entry(hass, config_entry)
    start = config_entry.runtime_data.data.finished
    events = async_capture_events(hass, EVENT_DEVICE_BACK)
    await leave_and_return(hass, config_entry, fake_nmap, freezer)
    assert [event.data for event in events] == [
        {
            "config_entry_id": config_entry.entry_id,
            "entry_title": IP_RANGE,
            "mac": PRINTER,
            "ip": PRINTER_IP,
            "name": "Brother Printer",
            "type": "Printer",
            "vendor": "Brother",
            "hostname": "",
            "manufacturer": None,
            "model": None,
            "ha_name": None,
            "away": 61 * 60,
            "last_seen": iso(start),
        }
    ]


async def test_left_event(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device that stops being active is reported once."""
    await setup_entry(hass, config_entry)
    start = config_entry.runtime_data.data.finished
    events = async_capture_events(hass, EVENT_DEVICE_LEFT)
    del fake_nmap.hosts[PRINTER_IP]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    freezer.tick(timedelta(minutes=15))
    await rescan(hass, config_entry)
    assert [event.data for event in events] == [
        {
            "config_entry_id": config_entry.entry_id,
            "entry_title": IP_RANGE,
            "mac": PRINTER,
            "ip": PRINTER_IP,
            "name": "Brother Printer",
            "type": "Printer",
            "vendor": "Brother",
            "hostname": "",
            "manufacturer": None,
            "model": None,
            "ha_name": None,
            "last_seen": iso(start),
            "online_since": iso(start),
        }
    ]


async def test_no_back_or_left_within_grace(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Skipping a scan within the grace period isn't leaving or coming back."""
    await setup_entry(hass, config_entry)
    back = async_capture_events(hass, EVENT_DEVICE_BACK)
    left = async_capture_events(hass, EVENT_DEVICE_LEFT)
    await leave_and_return(
        hass,
        config_entry,
        fake_nmap,
        freezer,
        away=timedelta(minutes=10),
        back_after=timedelta(minutes=10),
    )
    assert back == []
    assert left == []


async def test_no_back_or_left_on_first_scan_after_reload(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The first scan after a reload has nothing to compare with."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts[PRINTER_IP]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    back = async_capture_events(hass, EVENT_DEVICE_BACK)
    left = async_capture_events(hass, EVENT_DEVICE_LEFT)

    fake_nmap.hosts[PRINTER_IP] = DEFAULT_HOSTS[PRINTER_IP]
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(hours=2))
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert back == []
    assert left == []


async def test_activity_sensor_entries(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """New, left and back entries are listed newest first, with current names."""
    await setup_entry(hass, config_entry)
    assert hass.states.get(ACTIVITY_SENSOR).attributes["entries"] == []
    freezer.tick(timedelta(minutes=15))
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    new_at = config_entry.runtime_data.data.finished
    await leave_and_return(hass, config_entry, fake_nmap, freezer)
    back_at = config_entry.runtime_data.data.finished
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": NEW_MAC, "name": "Plug"}, blocking=True
    )

    state = hass.states.get(ACTIVITY_SENSOR)
    assert state.state == back_at.isoformat(timespec="seconds")
    entries = state.attributes["entries"]
    assert [(e["event"], e["mac"], e["name"]) for e in entries] == [
        ("back", PRINTER, "Brother Printer"),
        ("left", PRINTER, "Brother Printer"),
        ("new", NEW_MAC, "Plug"),
    ]
    assert entries[0] == {
        "time": iso(back_at),
        "event": "back",
        "mac": PRINTER,
        "ip": PRINTER_IP,
        "name": "Brother Printer",
        "type": "Printer",
        "vendor": "Brother",
        "hostname": "",
        "away": 61 * 60,
    }
    assert entries[2]["time"] == iso(new_at)
    assert entries[2]["away"] is None


async def test_activity_skips_ignored(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Ignored devices fire no events and their entries are hidden."""
    await setup_with_options(hass, config_entry, **{CONF_IGNORED_DEVICES: PHONE})
    left = async_capture_events(hass, EVENT_DEVICE_LEFT)
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(minutes=15))
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert left == []
    coordinator = config_entry.runtime_data
    assert [e["mac"] for e in coordinator.activity_entries()] == [NEW_MAC]

    coordinator.async_apply_ignored({PHONE, NEW_MAC})
    await hass.async_block_till_done()
    assert hass.states.get(ACTIVITY_SENSOR).attributes["entries"] == []


async def test_new_activity_for_named_first_sighting(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A named device seen for the first time is new activity, without an alert."""
    await setup_with_options(
        hass,
        config_entry,
        **{CONF_DEVICES: config_entry.options[CONF_DEVICES] + f"\n{SPARE};Spare"},
    )
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    fake_nmap.hosts["192.168.1.60"] = host("192.168.1.60", SPARE)
    await rescan(hass, config_entry)
    assert events == []
    entries = hass.states.get(ACTIVITY_SENSOR).attributes["entries"]
    assert [(e["event"], e["name"]) for e in entries] == [("new", "Spare")]


def describe(
    hass: HomeAssistant, event_type: str, data: dict[str, Any]
) -> dict[str, str]:
    """Return the logbook entry Network Scanner describes for an event."""
    described: dict[str, Callable[[Event], dict[str, str]]] = {}

    def collect(domain: str, name: str, callback: Callable) -> None:
        assert domain == DOMAIN
        described[name] = callback

    async_describe_events(hass, collect)
    return described[event_type](Event(event_type, data))


async def test_logbook_descriptions(hass: HomeAssistant, integration: None) -> None:
    """The three events read naturally in the logbook."""
    assert describe(
        hass,
        EVENT_NEW_DEVICE,
        {"mac": NEW_MAC, "ip": "192.168.1.47", "vendor": "Espressif Inc."},
    ) == {
        "name": "Espressif Inc.",
        "message": "joined the network for the first time (192.168.1.47)",
    }
    assert describe(
        hass,
        EVENT_DEVICE_BACK,
        {"mac": PRINTER, "ip": PRINTER_IP, "name": "TV", "away": 3 * 86400},
    ) == {"name": "TV", "message": "is back after 3 days (192.168.1.10)"}
    assert describe(
        hass,
        EVENT_DEVICE_LEFT,
        {
            "mac": PHONE,
            "ip": "",
            "name": "Unknown Device",
            "vendor": "",
            "hostname": "",
        },
    ) == {"name": PHONE, "message": "left the network"}


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0, "1 min"),
        (600, "10 min"),
        (3599, "59 min"),
        (3600, "1 h"),
        (86399, "23 h"),
        (86400, "1 day"),
        (3 * 86400 + 5, "3 days"),
    ],
)
async def test_format_duration(
    hass: HomeAssistant, integration: None, seconds: int, text: str
) -> None:
    """Durations read as minutes, hours or days."""
    assert format_duration(hass, seconds) == text


async def test_scans_without_macs_are_not_everyone_leaving(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Scans that see no MAC addresses for a while don't make devices leave and return.

    Only a device that's really gone when MAC addresses are seen again leaves.
    """
    await setup_entry(hass, config_entry)
    back = async_capture_events(hass, EVENT_DEVICE_BACK)
    left = async_capture_events(hass, EVENT_DEVICE_LEFT)
    hosts = dict(fake_nmap.hosts)
    fake_nmap.hosts = {"192.168.1.2": hosts["192.168.1.2"]}
    for _ in range(8):
        freezer.tick(timedelta(minutes=15))
        await rescan(hass, config_entry)
    del hosts[PRINTER_IP]
    fake_nmap.hosts = hosts
    freezer.tick(timedelta(minutes=15))
    await rescan(hass, config_entry)
    assert back == []
    assert [event.data["mac"] for event in left] == [PRINTER]


async def test_no_back_for_device_last_seen_before_start(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After a restart, a device seen only before it isn't reported as back.

    Home Assistant may have been off for hours: whether the device was away
    meanwhile is unknown.
    """
    await setup_entry(hass, config_entry)
    phone = fake_nmap.hosts.pop("192.168.1.9")
    freezer.tick(timedelta(hours=2))
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    back = async_capture_events(hass, EVENT_DEVICE_BACK)
    fake_nmap.hosts["192.168.1.9"] = phone
    freezer.tick(timedelta(minutes=15))
    await rescan(hass, config_entry)
    assert back == []


async def test_logbook_label_skips_unknown_vendor(
    hass: HomeAssistant, integration: None
) -> None:
    """A device without a vendor is shown by its MAC address."""
    assert describe(
        hass,
        EVENT_DEVICE_LEFT,
        {"mac": PHONE, "ip": "", "name": "Unknown Device", "vendor": "Unknown"},
    ) == {"name": PHONE, "message": "left the network"}


async def test_activity_state_skips_ignored_entries(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Last activity's time comes from entries that are shown."""
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert hass.states.get(ACTIVITY_SENSOR).state != "unknown"
    await hass.services.async_call(
        DOMAIN, "ignore_device", {"mac": NEW_MAC}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(ACTIVITY_SENSOR).state == "unknown"
