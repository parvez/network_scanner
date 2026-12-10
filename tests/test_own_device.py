"""Tests for listing Home Assistant's own machine."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.network_scanner.const import (
    CONF_DEVICES,
    DOMAIN,
    EVENT_DEVICE_BACK,
    EVENT_DEVICE_LEFT,
    EVENT_NEW_DEVICE,
)
from custom_components.network_scanner.coordinator import missing_mac_issue_id
from custom_components.network_scanner.own_device import (
    async_own_addresses,
    read_interface_macs,
)

from .conftest import DEVICES_SENSOR, FakeNmap, host, rescan, setup_entry
from .test_activity import ACTIVITY_SENSOR
from .test_config_flow import open_step, selector_options
from .test_presence import active, setup_with_options

HA_MAC = "DC:A6:32:01:02:03"


def adapter(name: str, address: str) -> dict[str, Any]:
    """Return a network adapter as Home Assistant's network integration lists it."""
    return {
        "name": name,
        "index": 1,
        "enabled": True,
        "auto": True,
        "default": True,
        "ipv4": [{"address": address, "network_prefix": 24}],
        "ipv6": [],
    }


def test_read_interface_macs(tmp_path: Path) -> None:
    """MACs come from the interfaces' address files; empty or odd ones are skipped."""
    for name, address in (
        ("eth0", "dc:a6:32:01:02:03\n"),
        ("lo", "00:00:00:00:00:00\n"),
    ):
        (tmp_path / name).mkdir()
        (tmp_path / name / "address").write_text(address)
    names = {"eth0", "lo", "wlan0", "../eth0"}
    assert read_interface_macs(names, tmp_path) == {"eth0": HA_MAC}


async def test_own_addresses_from_adapters(hass: HomeAssistant, tmp_path: Path) -> None:
    """Each of Home Assistant's IPv4 addresses maps to its interface's MAC."""
    (tmp_path / "eth0").mkdir()
    (tmp_path / "eth0" / "address").write_text("dc:a6:32:01:02:03\n")
    with (
        patch(
            "custom_components.network_scanner.own_device.network.async_get_adapters",
            return_value=[adapter("eth0", "192.168.1.2"), adapter("lo", "127.0.0.1")],
        ),
        patch("custom_components.network_scanner.own_device.SYS_CLASS_NET", tmp_path),
    ):
        assert await async_own_addresses(hass) == {"192.168.1.2": HA_MAC}


async def test_own_addresses_survive_errors(hass: HomeAssistant) -> None:
    """If the adapters can't be read, there's simply no own machine."""
    with patch(
        "custom_components.network_scanner.own_device.network.async_get_adapters",
        side_effect=OSError("no"),
    ):
        assert await async_own_addresses(hass) == {}


async def test_own_machine_listed(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    own_addresses: dict[str, str],
) -> None:
    """Home Assistant's machine is listed by its own MAC, quietly."""
    await setup_entry(hass, config_entry)
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    own_addresses["192.168.1.2"] = HA_MAC
    await rescan(hass, config_entry)
    me = next(d for d in active(hass) if d["mac"] == HA_MAC)
    assert (me["ip"], me["name"], me["type"]) == ("192.168.1.2", "Home Assistant", "")
    assert hass.states.get(DEVICES_SENSOR).state == "4"
    assert events == []
    assert hass.states.get(ACTIVITY_SENSOR).attributes["entries"] == []


async def test_own_machine_named_in_known_devices(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    own_addresses: dict[str, str],
) -> None:
    """A name in Known devices wins; it's never offered to name."""
    own_addresses["192.168.1.2"] = HA_MAC
    await setup_with_options(
        hass,
        config_entry,
        **{
            CONF_DEVICES: config_entry.options[CONF_DEVICES] + f"\n{HA_MAC};Pi 5;Server"
        },
    )
    me = next(d for d in active(hass) if d["mac"] == HA_MAC)
    assert (me["name"], me["type"]) == ("Pi 5", "Server")

    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_DEVICES: ""}
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    result = await open_step(hass, config_entry, "name_device")
    offered = {option["value"] for option in selector_options(result, "device")}
    assert HA_MAC not in offered
    assert offered


async def test_missing_mac_repair_ignores_own_machine(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    own_addresses: dict[str, str],
    issue_registry: ir.IssueRegistry,
) -> None:
    """When nmap sees no other MACs (not root), the repair notice still appears."""
    own_addresses["192.168.1.2"] = HA_MAC
    fake_nmap.hosts = {ip: host(ip) for ip in ("192.168.1.2", "192.168.1.9")}
    await setup_entry(hass, config_entry)
    issue_id = missing_mac_issue_id(config_entry.entry_id)
    assert issue_registry.async_get_issue(DOMAIN, issue_id) is not None


async def test_scans_seeing_only_own_machine_report_nothing(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    own_addresses: dict[str, str],
    freezer: Any,
) -> None:
    """A network outage isn't everyone leaving just because Home Assistant answers."""
    from datetime import timedelta

    own_addresses["192.168.1.2"] = HA_MAC
    await setup_entry(hass, config_entry)
    back = async_capture_events(hass, EVENT_DEVICE_BACK)
    left = async_capture_events(hass, EVENT_DEVICE_LEFT)
    hosts = dict(fake_nmap.hosts)
    fake_nmap.hosts = {"192.168.1.2": hosts["192.168.1.2"]}
    for _ in range(8):
        freezer.tick(timedelta(minutes=15))
        await rescan(hass, config_entry)
    fake_nmap.hosts = hosts
    freezer.tick(timedelta(minutes=15))
    await rescan(hass, config_entry)
    assert back == []
    assert left == []


async def test_scans_seeing_only_own_machine_do_not_seed(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    own_addresses: dict[str, str],
) -> None:
    """If nmap can't see MACs at first, fixing that later doesn't alert for everything."""
    own_addresses["192.168.1.2"] = HA_MAC
    hosts = dict(fake_nmap.hosts)
    fake_nmap.hosts = {ip: host(ip) for ip in hosts}
    await setup_entry(hass, config_entry)
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    fake_nmap.hosts = hosts
    await rescan(hass, config_entry)
    assert events == []
    assert hass.states.get(ACTIVITY_SENSOR).attributes["entries"] == []
