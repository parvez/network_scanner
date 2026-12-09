"""Tests for naming devices: the name_device action and phone replies."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError

from custom_components.network_scanner.alerts import action_id
from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IP_RANGE,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)
from custom_components.network_scanner.naming import clean_reply_name

from .conftest import (
    DEVICES_SENSOR,
    NEW_MAC,
    FakeNmap,
    add_new_host,
    entry_with_phones,
    rescan,
    setup_entry,
)

ORIGINAL_LIST = "bc:14:14:f1:81:1b;Brother Printer;Printer"


async def name_device(hass: HomeAssistant, **data: Any) -> None:
    """Call the name_device action."""
    await hass.services.async_call(DOMAIN, "name_device", data, blocking=True)


def devices_text(entry: MockConfigEntry) -> str:
    """Return an entry's Known devices text."""
    return entry.options[CONF_DEVICES]


def device_names(hass: HomeAssistant) -> dict[str, str]:
    """Return the names in the first entry's device list, by MAC."""
    devices = hass.states.get(DEVICES_SENSOR).attributes["devices"]
    return {device["mac"]: device["name"] for device in devices}


async def test_name_device_appends_without_rescan(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """Naming adds the device to Known devices, shows it at once and clears alerts."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    scans = len(fake_nmap.scans)

    await name_device(hass, mac="24-0a-c4-12-34-56", name=" Kitchen plug ")

    assert devices_text(config_entry) == (
        f"{ORIGINAL_LIST}\n24:0A:C4:12:34:56;Kitchen plug"
    )
    assert device_names(hass)[NEW_MAC] == "Kitchen plug"
    assert len(fake_nmap.scans) == scans
    assert phone[1][-1].data["message"] == "clear_notification"


async def test_name_device_renames_keeping_type(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Naming a known device renames it and keeps its type."""
    await setup_entry(hass, config_entry)
    await name_device(hass, mac="BC:14:14:F1:81:1B", name="Office printer")
    assert devices_text(config_entry) == "bc:14:14:f1:81:1b;Office printer;Printer"
    assert device_names(hass)["BC:14:14:F1:81:1B"] == "Office printer"


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"mac": "nope", "name": "x"}, "invalid_mac"),
        ({"mac": NEW_MAC, "name": "a;b"}, "invalid_name"),
        ({"mac": NEW_MAC, "name": "  "}, "invalid_name"),
        (
            {"mac": NEW_MAC, "name": "x", "config_entry_id": "missing"},
            "entry_not_found",
        ),
    ],
)
async def test_name_device_rejects(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    data: dict[str, str],
    key: str,
) -> None:
    """Bad MACs, bad names and unknown entries are refused, changing nothing."""
    await setup_entry(hass, config_entry)
    with pytest.raises(ServiceValidationError) as err:
        await name_device(hass, **data)
    assert err.value.translation_key == key
    assert devices_text(config_entry) == ORIGINAL_LIST


async def test_name_device_entry_targeting(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Without an entry, every entry that has seen the device is updated."""
    other = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title="10.0.0.0/24",
        unique_id="10.0.0.0/24",
        data={CONF_IP_RANGE: "10.0.0.0/24"},
        options={CONF_DEVICES: "", CONF_SCAN_INTERVAL: 900, CONF_EXTRA_ARGUMENTS: ""},
    )
    await setup_entry(hass, config_entry)
    await setup_entry(hass, other)

    await name_device(hass, mac="AA:BB:CC:00:00:09", name="Phone")
    assert devices_text(other) == "AA:BB:CC:00:00:09;Phone"
    assert devices_text(config_entry) == f"{ORIGINAL_LIST}\nAA:BB:CC:00:00:09;Phone"

    await name_device(
        hass, mac="AA:BB:CC:00:00:01", name="Router", config_entry_id=other.entry_id
    )
    assert devices_text(other) == "AA:BB:CC:00:00:09;Phone\nAA:BB:CC:00:00:01;Router"
    assert "Router" not in devices_text(config_entry)

    with pytest.raises(ServiceValidationError) as err:
        await name_device(hass, mac="11:22:33:44:55:66", name="New")
    assert err.value.translation_key == "entry_required"


async def test_name_device_single_entry_unseen_mac(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """With one entry, a device it hasn't seen yet can still be named ahead of time."""
    await setup_entry(hass, config_entry)
    await name_device(hass, mac="11:22:33:44:55:66", name="New")
    assert devices_text(config_entry) == f"{ORIGINAL_LIST}\n11:22:33:44:55:66;New"


async def test_reply_names_device(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """A Name it reply names the device, fixing what would break the list."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)

    hass.bus.async_fire(
        "mobile_app_notification_action",
        {
            "action": action_id(config_entry.entry_id, NEW_MAC),
            "reply_text": "Kitchen; plug\nleft",
        },
    )
    await hass.async_block_till_done()

    assert devices_text(config_entry) == (
        f"{ORIGINAL_LIST}\n24:0A:C4:12:34:56;Kitchen, plug left"
    )
    assert device_names(hass)[NEW_MAC] == "Kitchen, plug left"
    assert phone[1][-1].data["message"] == "clear_notification"


@pytest.mark.parametrize(
    "event_data",
    [
        {"action": "ACTION_ID", "reply_text": "   "},
        {"action": "ACTION_ID"},
        {
            "action": "NETWORK_SCANNER_NAME_01UNKNOWNENTRY_240AC4123456",
            "reply_text": "Plug",
        },
        {"action": "SOMETHING_ELSE", "reply_text": "Plug"},
    ],
)
async def test_reply_ignored(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    event_data: dict[str, str],
) -> None:
    """Empty replies, unknown entries and other apps' actions change nothing."""
    await setup_entry(hass, config_entry)
    if event_data["action"] == "ACTION_ID":
        event_data = {
            **event_data,
            "action": action_id(config_entry.entry_id, NEW_MAC),
        }
    hass.bus.async_fire("mobile_app_notification_action", event_data)
    await hass.async_block_till_done()
    assert devices_text(config_entry) == ORIGINAL_LIST


def test_clean_reply_name() -> None:
    """Semicolons become commas and line breaks become spaces."""
    assert clean_reply_name(" a;b\n c ") == "a,b c"
