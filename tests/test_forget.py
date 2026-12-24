"""Tests for forgetting single devices from Configure > Forget devices."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType

from custom_components.network_scanner.const import (
    CONF_IGNORED_DEVICES,
    EVENT_DEVICE_LEFT,
    EVENT_NEW_DEVICE,
    MAX_NAMEABLE_DEVICES,
)

from .conftest import (
    NEW_MAC,
    FakeNmap,
    add_new_host,
    entry_with_phones,
    rescan,
    setup_entry,
)
from .test_config_flow import open_step, selector_options
from .test_memory import NOW, A, B, dev, loaded_memory
from .test_presence import PHONE, active

PRINTER = "BC:14:14:F1:81:1B"


async def forget(hass: HomeAssistant, entry: MockConfigEntry, *macs: str) -> dict:
    """Pick devices in Forget devices and submit."""
    result = await open_step(hass, entry, "forget_devices")
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"devices": list(macs)}
    )
    await hass.async_block_till_done()
    return result


async def test_memory_forgets_only_the_given_device(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A forgotten device and its activity stay gone after a restart."""
    memory = await loaded_memory(hass)
    memory.record([dev(A), dev(B)], NOW)
    memory.add_activity(
        [
            {
                "time": NOW.isoformat(),
                "event": "new",
                "mac": mac,
                "ip": "",
                "away": None,
            }
            for mac in (A, B)
        ]
    )
    await memory.async_forget({A})

    for current in (memory, await loaded_memory(hass)):
        assert A not in current
        assert B in current
        assert [entry["mac"] for entry in current.activity] == [B]


async def test_forget_removes_only_picked_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """The picked device leaves the lists at once; others and settings stay."""
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    options = dict(config_entry.options)
    scans = len(fake_nmap.scans)

    result = await forget(hass, config_entry, PHONE)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert dict(config_entry.options) == options
    assert len(fake_nmap.scans) == scans
    macs = {device["mac"] for device in active(hass)}
    assert PHONE not in macs
    assert {NEW_MAC, PRINTER} <= macs
    offered = selector_options(
        await open_step(hass, config_entry, "name_device"), "device"
    )
    values = {option["value"] for option in offered}
    assert PHONE not in values
    assert NEW_MAC in values


async def test_forgotten_device_leaves_silently(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A forgotten device that's gone stays gone, without a left event."""
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.9"]
    await forget(hass, config_entry, PHONE)
    left = async_capture_events(hass, EVENT_DEVICE_LEFT)

    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)

    assert left == []
    assert PHONE not in config_entry.runtime_data.memory


async def test_forgotten_device_is_new_when_seen_again(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A forgotten device still on the network is reported as new by the next scan."""
    await setup_entry(hass, config_entry)
    new = async_capture_events(hass, EVENT_NEW_DEVICE)
    await forget(hass, config_entry, PHONE)
    await rescan(hass, config_entry)
    assert [event.data["mac"] for event in new] == [PHONE]


async def test_forget_clears_alerts(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """Forgetting a device clears its alert from the phones."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    await forget(hass, config_entry, NEW_MAC)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert phone[1][-1].data["message"] == "clear_notification"


async def test_forget_needs_a_choice(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Submitting without picking a device shows an error and forgets nothing."""
    await setup_entry(hass, config_entry)
    result = await forget(hass, config_entry)
    assert result["errors"] == {"devices": "no_devices_picked"}
    assert PHONE in config_entry.runtime_data.memory


async def test_forget_offers_every_unknown_device(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Old devices past the naming list's limit can be forgotten; named ones can't."""
    await setup_entry(hass, config_entry)
    extra = [dev(f"AA:BB:CC:00:01:{i:02X}") for i in range(MAX_NAMEABLE_DEVICES + 5)]
    config_entry.runtime_data.memory.record(extra, NOW)
    offered = selector_options(
        await open_step(hass, config_entry, "forget_devices"), "devices"
    )
    values = {option["value"] for option in offered}
    assert {device["mac"] for device in extra} <= values
    assert PRINTER not in values


async def test_forget_hides_ignored_and_aborts_when_empty(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """With every unknown device ignored there's nothing to forget."""
    await setup_entry(hass, config_entry)
    offered = selector_options(
        await open_step(hass, config_entry, "forget_devices"), "devices"
    )
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_IGNORED_DEVICES: "\n".join(option["value"] for option in offered),
        },
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    result = await open_step(hass, config_entry, "forget_devices")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_to_forget"


async def test_forget_aborts_when_not_loaded(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A disabled or failed entry has no list to offer."""
    await setup_entry(hass, config_entry)
    await hass.config_entries.async_unload(config_entry.entry_id)
    result = await open_step(hass, config_entry, "forget_devices")
    assert result["reason"] == "no_devices_to_forget"
