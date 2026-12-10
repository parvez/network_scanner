"""Tests for the device fields and ignore list added in 3.2."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from homeassistant.core import HomeAssistant

from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_IGNORED_DEVICES,
    EVENT_NEW_DEVICE,
)
from custom_components.network_scanner.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import (
    DEFAULT_HOSTS,
    DEVICES_SENSOR,
    NEW_MAC,
    FakeNmap,
    add_new_host,
    nmap_xml,
    rescan,
    setup_entry,
)
from .test_presence import (
    PHONE,
    PRINTER,
    ROUTER,
    SPARE,
    active,
    inactive,
    setup_with_options,
)
from .test_recognition import add_registry_device


def device(hass: HomeAssistant, mac: str) -> dict[str, Any]:
    """Return a device from the active list."""
    return next(d for d in active(hass) if d["mac"] == mac)


def iso(moment: datetime) -> str:
    """Format a time the way the lists show it."""
    return moment.isoformat(timespec="seconds")


async def test_first_seen_and_in_latest_scan(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """first_seen stays at the first sighting; the latest scan found the device."""
    await setup_entry(hass, config_entry)
    first = config_entry.runtime_data.data.finished
    freezer.tick(timedelta(minutes=10))
    await rescan(hass, config_entry)
    printer = device(hass, PRINTER)
    assert printer["first_seen"] == iso(first)
    assert printer["in_latest_scan"] is True


async def test_grace_device_not_in_latest_scan(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device kept active by the grace period wasn't in the latest scan."""
    fake_nmap.xml = nmap_xml({"192.168.1.10": "144"})
    await setup_entry(hass, config_entry)
    freezer.tick(timedelta(minutes=10))
    del fake_nmap.hosts["192.168.1.10"]
    await rescan(hass, config_entry)
    printer = device(hass, PRINTER)
    assert printer["in_latest_scan"] is False
    assert printer["response_time"] is None


async def test_response_time_field(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Devices the scan found show nmap's response time in milliseconds."""
    fake_nmap.xml = nmap_xml({"192.168.1.10": "2350"})
    await setup_entry(hass, config_entry)
    assert device(hass, PRINTER)["response_time"] == 2.35
    assert device(hass, ROUTER)["response_time"] is None


async def test_recognition_fields(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device Home Assistant knows by its MAC gets its brand, model and kind."""
    add_registry_device(hass, PRINTER, ("light",))
    await setup_entry(hass, config_entry)
    printer = device(hass, PRINTER)
    assert (
        printer["manufacturer"],
        printer["model"],
        printer["ha_name"],
        printer["kind"],
    ) == ("Shelly", "Plus 1PM", "shellyplus1pm-a8032ab12345", "Light")
    assert device(hass, ROUTER)["manufacturer"] is None


async def test_online_periods_and_uptime(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Online for 2 h, away 2 h, back: two periods and 50% uptime."""
    await setup_entry(hass, config_entry)
    start = config_entry.runtime_data.data.finished
    freezer.tick(timedelta(hours=2))
    await rescan(hass, config_entry)
    del fake_nmap.hosts["192.168.1.10"]
    freezer.tick(timedelta(hours=1))
    await rescan(hass, config_entry)
    away = next(d for d in inactive(config_entry) if d["mac"] == PRINTER)
    assert away["online_periods"] == [[iso(start), iso(start + timedelta(hours=2))]]
    assert away["uptime"] == round(200 / 3, 1)

    fake_nmap.hosts["192.168.1.10"] = DEFAULT_HOSTS["192.168.1.10"]
    freezer.tick(timedelta(hours=1))
    await rescan(hass, config_entry)
    back = start + timedelta(hours=4)
    printer = device(hass, PRINTER)
    assert printer["online_periods"] == [
        [iso(start), iso(start + timedelta(hours=2))],
        [iso(back), iso(back)],
    ]
    assert printer["uptime"] == 50.0
    assert device(hass, ROUTER)["uptime"] == 100.0


async def test_uptime_counts_from_first_seen(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device that appeared an hour ago and stayed is 100% up, not 4%."""
    await setup_entry(hass, config_entry)
    freezer.tick(timedelta(hours=1))
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    freezer.tick(timedelta(minutes=30))
    await rescan(hass, config_entry)
    assert device(hass, NEW_MAC)["uptime"] == 100.0


async def test_periods_older_than_a_day_are_cut(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device online for two days shows one period covering the last 24 h."""
    await setup_entry(hass, config_entry)
    for _ in range(4):
        freezer.tick(timedelta(hours=12))
        await rescan(hass, config_entry)
    now = config_entry.runtime_data.data.finished
    router = device(hass, ROUTER)
    assert router["online_periods"] == [[iso(now - timedelta(hours=24)), iso(now)]]
    assert router["uptime"] == 100.0


async def test_never_seen_named_device_fields(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A named device that was never seen has no history."""
    await setup_with_options(
        hass,
        config_entry,
        **{CONF_DEVICES: config_entry.options[CONF_DEVICES] + f"\n{SPARE};Spare"},
    )
    spare = next(d for d in inactive(config_entry) if d["mac"] == SPARE)
    assert spare["first_seen"] is None
    assert spare["in_latest_scan"] is False
    assert spare["online_periods"] == []
    assert spare["uptime"] is None


async def test_ignored_device_hidden(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """An ignored device is left out of the list and the count."""
    await setup_with_options(
        hass, config_entry, **{CONF_IGNORED_DEVICES: "aa:bb:cc:00:00:09;guest"}
    )
    assert PHONE not in {d["mac"] for d in active(hass)}
    assert hass.states.get(DEVICES_SENSOR).state == "2"


async def test_known_wins_over_ignored(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device in Known devices is shown even if it's also ignored."""
    await setup_with_options(hass, config_entry, **{CONF_IGNORED_DEVICES: PRINTER})
    assert device(hass, PRINTER)["name"] == "Brother Printer"


async def test_ignored_device_fires_no_new_device_event(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A new device that's already ignored isn't reported or listed."""
    await setup_with_options(hass, config_entry, **{CONF_IGNORED_DEVICES: NEW_MAC})
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert events == []
    assert NEW_MAC not in {d["mac"] for d in active(hass)}


async def test_diagnostics_hide_ignored_and_ha_names(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Diagnostics count ignored devices and activity but redact their details."""
    add_registry_device(hass, PRINTER)
    await setup_with_options(hass, config_entry, **{CONF_IGNORED_DEVICES: PHONE})
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diagnostics["entry"]["options"][CONF_IGNORED_DEVICES] == "**REDACTED**"
    assert diagnostics["ignored_devices"] == 1
    assert diagnostics["activity_entries"] == 0
    assert diagnostics["history_since"] is not None
    printer = next(
        d for d in diagnostics["last_scan"]["devices"] if d["type"] == "Printer"
    )
    assert printer["ha_name"] == "**REDACTED**"
