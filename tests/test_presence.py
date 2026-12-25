"""Tests for active and inactive devices."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from custom_components.network_scanner.alerts import action_id
from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_INACTIVE_AFTER,
    CONF_SCAN_INTERVAL,
)
from custom_components.network_scanner.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.network_scanner.scanner import KnownDevice

from .conftest import DEVICES_SENSOR, FakeNmap, host, rescan, setup_entry

PRINTER = "BC:14:14:F1:81:1B"
ROUTER = "AA:BB:CC:00:00:01"
PHONE = "AA:BB:CC:00:00:09"
SPARE = "11:22:33:44:55:66"


def active(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return the active device list."""
    return hass.states.get(DEVICES_SENSOR).attributes["devices"]


INACTIVE_SENSOR = "sensor.network_scanner_inactive_devices"


def inactive(entry: MockConfigEntry) -> list[dict[str, Any]]:
    """Return the inactive device list, as the Inactive devices sensor shows it."""
    return entry.runtime_data.hass.states.get(INACTIVE_SENSOR).attributes["devices"]


async def setup_with_options(
    hass: HomeAssistant, entry: MockConfigEntry, **options: Any
) -> None:
    """Set up an entry after changing its options."""
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={**entry.options, **options})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_active_devices_have_status_and_last_seen(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """The first scan's devices are active and last seen at that scan."""
    await setup_entry(hass, config_entry)
    finished = config_entry.runtime_data.data.finished
    assert {(d["status"], d["last_seen"]) for d in active(hass)} == {
        ("active", finished.isoformat(timespec="seconds"))
    }


async def test_device_stays_active_within_grace(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device missing from a scan stays active, with its last known details."""
    await setup_entry(hass, config_entry)
    first = config_entry.runtime_data.data.finished
    freezer.tick(timedelta(minutes=10))
    del fake_nmap.hosts["192.168.1.10"]
    await rescan(hass, config_entry)

    printer = next(d for d in active(hass) if d["mac"] == PRINTER)
    assert printer["status"] == "active"
    assert printer["last_seen"] == first.isoformat(timespec="seconds")
    assert printer["name"] == "Brother Printer"
    assert printer["ip"] == "192.168.1.10"
    assert len(active(hass)) == 3
    assert hass.states.get(DEVICES_SENSOR).state == "3"


async def test_named_device_goes_inactive_after_grace(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A named device unseen for longer than the grace period is inactive."""
    await setup_entry(hass, config_entry)
    first = config_entry.runtime_data.data.finished
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)

    assert len(active(hass)) == 2
    assert inactive(config_entry) == [
        {
            "ip": "192.168.1.10",
            "mac": PRINTER,
            "name": "Brother Printer",
            "type": "Printer",
            "vendor": "Brother",
            "hostname": "",
            "status": "inactive",
            "last_seen": first.isoformat(timespec="seconds"),
            "online_since": None,
            "first_seen": first.isoformat(timespec="seconds"),
            "in_latest_scan": False,
            "response_time": None,
            "manufacturer": None,
            "model": None,
            "ha_name": None,
            "kind": None,
            "services": [],
            "online_periods": [[first.isoformat(timespec="seconds")] * 2],
            "uptime": 0.0,
        }
    ]


async def test_unknown_device_never_inactive(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An unknown device that leaves drops out of both lists."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert PHONE not in {d["mac"] for d in active(hass)}
    assert inactive(config_entry) == []


async def test_inactive_order_and_never_seen(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Inactive devices are newest first; named devices never seen come last."""
    await setup_with_options(
        hass,
        config_entry,
        **{
            CONF_DEVICES: f"{SPARE};Spare phone\n"
            f"{ROUTER.lower()};Router\n"
            "bc:14:14:f1:81:1b;Brother Printer;Printer"
        },
    )
    del fake_nmap.hosts["192.168.1.1"]
    freezer.tick(timedelta(minutes=1))
    await rescan(hass, config_entry)
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=1))
    await rescan(hass, config_entry)
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)

    assert [d["mac"] for d in inactive(config_entry)] == [PRINTER, ROUTER, SPARE]
    never_seen = inactive(config_entry)[-1]
    assert never_seen["last_seen"] is None
    assert never_seen["online_since"] is None
    assert never_seen["ip"] == ""
    assert never_seen["name"] == "Spare phone"


async def test_grace_follows_setting(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Mark inactive after sets the grace period."""
    await setup_with_options(hass, config_entry, **{CONF_INACTIVE_AFTER: 300})
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=6))
    await rescan(hass, config_entry)
    assert [d["mac"] for d in inactive(config_entry)] == [PRINTER]


async def test_naming_moves_device_without_rescan(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Naming a device updates both lists at once, without scanning."""
    await setup_entry(hass, config_entry)
    scans = len(fake_nmap.scans)
    config_entry.runtime_data.async_apply_known_devices(
        {
            PRINTER: KnownDevice("Brother Printer", "Printer"),
            SPARE: KnownDevice("Spare phone", ""),
        }
    )
    assert [d["mac"] for d in inactive(config_entry)] == [SPARE]
    assert len(fake_nmap.scans) == scans


async def test_inactive_sensor(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The Inactive devices sensor counts and lists inactive named devices."""
    await setup_entry(hass, config_entry)
    assert hass.states.get(INACTIVE_SENSOR).state == "0"
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)

    state = hass.states.get(INACTIVE_SENSOR)
    assert state.state == "1"
    assert state.attributes["unit_of_measurement"] == "Devices"
    assert state.attributes["friendly_name"] == "Network Scanner Inactive devices"
    assert [d["mac"] for d in state.attributes["devices"]] == [PRINTER]


async def test_failed_scan_makes_both_lists_unavailable(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """After a failed scan, neither list shows stale devices."""
    await setup_entry(hass, config_entry)
    fake_nmap.scan_error = OSError("boom")
    await rescan(hass, config_entry)
    assert hass.states.get(DEVICES_SENSOR).state == "unavailable"
    assert hass.states.get(INACTIVE_SENSOR).state == "unavailable"


async def test_default_grace_covers_long_scan_interval(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without a chosen grace, a device can miss one scan however long the interval."""
    await setup_with_options(hass, config_entry, **{CONF_SCAN_INTERVAL: 3600})
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=61))
    await rescan(hass, config_entry)
    assert PRINTER in {d["mac"] for d in active(hass)}
    assert inactive(config_entry) == []


LAST_SCAN_SENSOR = "sensor.network_scanner_last_scan"


async def test_last_seen_matches_last_scan(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Devices found by the latest scan have exactly the Last scan time."""
    await setup_entry(hass, config_entry)
    last_scan = hass.states.get(LAST_SCAN_SENSOR).state
    assert {d["last_seen"] for d in active(hass)} == {last_scan}


async def test_diagnostics_separate_scanned_from_grace(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Diagnostics show what the scan itself found, apart from grace devices."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=10))
    await rescan(hass, config_entry)
    last_scan = (await async_get_config_entry_diagnostics(hass, config_entry))[
        "last_scan"
    ]
    assert last_scan["devices_found"] == 3
    assert last_scan["scanned_devices"] == 2


async def test_reply_names_departed_device_into_inactive(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Naming an unknown device that has left, from a phone, lists it as inactive."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert inactive(config_entry) == []

    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": action_id(config_entry.entry_id, PHONE), "reply_text": "Ana"},
    )
    await hass.async_block_till_done()
    assert [(d["mac"], d["name"]) for d in inactive(config_entry)] == [(PHONE, "Ana")]


async def test_action_renames_grace_device_at_once(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An unknown device kept active by grace is renamed straight away."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(minutes=10))
    await rescan(hass, config_entry)
    phone = next(d for d in active(hass) if d["mac"] == PHONE)
    assert phone["name"] == "Unknown Device"

    await hass.services.async_call(
        "network_scanner", "name_device", {"mac": PHONE, "name": "Ana"}, blocking=True
    )
    phone = next(d for d in active(hass) if d["mac"] == PHONE)
    assert phone["name"] == "Ana"


async def test_grace_survives_reload(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After a reload, a device missing from the first scan is still in grace."""
    await setup_entry(hass, config_entry)
    first = hass.states.get(LAST_SCAN_SENSOR).state
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=10))
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    printer = next(d for d in active(hass) if d["mac"] == PRINTER)
    assert printer["last_seen"] == first


async def test_same_mac_on_two_addresses(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Each address is listed while answering; grace keeps one entry per device."""
    fake_nmap.hosts["192.168.1.11"] = host("192.168.1.11", PRINTER, "Brother")
    await setup_entry(hass, config_entry)
    assert [d["ip"] for d in active(hass) if d["mac"] == PRINTER] == [
        "192.168.1.10",
        "192.168.1.11",
    ]

    del fake_nmap.hosts["192.168.1.10"]
    del fake_nmap.hosts["192.168.1.11"]
    freezer.tick(timedelta(minutes=10))
    await rescan(hass, config_entry)
    assert len([d for d in active(hass) if d["mac"] == PRINTER]) == 1


def printer_back(fake_nmap: FakeNmap) -> None:
    """Make the printer answer scans again."""
    fake_nmap.hosts["192.168.1.10"] = host("192.168.1.10", PRINTER, "Brother")


def online_since(hass: HomeAssistant, mac: str) -> str | None:
    """Return an active device's online_since."""
    return next(d for d in active(hass) if d["mac"] == mac)["online_since"]


async def test_online_since_on_active_devices(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Devices found by the first scan have been online since that scan."""
    await setup_entry(hass, config_entry)
    last_scan = hass.states.get(LAST_SCAN_SENSOR).state
    assert {d["online_since"] for d in active(hass)} == {last_scan}


async def test_online_since_kept_through_grace(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Skipping a scan within the grace period keeps a device's online_since."""
    await setup_entry(hass, config_entry)
    first = hass.states.get(LAST_SCAN_SENSOR).state
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=10))
    await rescan(hass, config_entry)
    assert online_since(hass, PRINTER) == first
    printer_back(fake_nmap)
    freezer.tick(timedelta(minutes=10))
    await rescan(hass, config_entry)
    assert online_since(hass, PRINTER) == first


async def test_online_since_resets_when_device_returns(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device back after being inactive has been online since its return."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert inactive(config_entry)[0]["online_since"] is None

    printer_back(fake_nmap)
    freezer.tick(timedelta(minutes=5))
    await rescan(hass, config_entry)
    assert online_since(hass, PRINTER) == hass.states.get(LAST_SCAN_SENSOR).state


async def test_online_since_survives_reload(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A reload doesn't restart anyone's online time."""
    await setup_entry(hass, config_entry)
    first = hass.states.get(LAST_SCAN_SENSOR).state
    freezer.tick(timedelta(minutes=10))
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert {d["online_since"] for d in active(hass)} == {first}


SCAN = timedelta(seconds=905)  # 15-minute interval plus a few seconds of scanning


async def test_online_since_kept_after_one_missed_scan(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """With real scan timing, missing one scan keeps a device's online time."""
    await setup_entry(hass, config_entry)
    first = hass.states.get(LAST_SCAN_SENSOR).state
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(SCAN)
    await rescan(hass, config_entry)
    printer_back(fake_nmap)
    freezer.tick(SCAN)
    await rescan(hass, config_entry)
    assert online_since(hass, PRINTER) == first


async def test_online_since_resets_after_two_missed_scans(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Missing scans until inactive restarts a device's online time on return."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.10"]
    for _ in range(2):
        freezer.tick(SCAN)
        await rescan(hass, config_entry)
    assert [d["mac"] for d in inactive(config_entry)] == [PRINTER]
    printer_back(fake_nmap)
    freezer.tick(SCAN)
    await rescan(hass, config_entry)
    assert online_since(hass, PRINTER) == hass.states.get(LAST_SCAN_SENSOR).state


async def test_online_since_kept_with_short_grace(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A grace period shorter than the scan interval doesn't restart anyone."""
    await setup_with_options(
        hass, config_entry, **{CONF_SCAN_INTERVAL: 3600, CONF_INACTIVE_AFTER: 1800}
    )
    first = hass.states.get(LAST_SCAN_SENSOR).state
    for _ in range(2):
        freezer.tick(timedelta(seconds=3605))
        await rescan(hass, config_entry)
    assert online_since(hass, PRINTER) == first
