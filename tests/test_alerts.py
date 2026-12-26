"""Tests for new-device alerts on phones."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr

from custom_components.network_scanner.alerts import (
    action_id,
    alert_message,
    alert_tag,
    async_clear_alerts,
    notify_service_for_device,
    parse_action_id,
)

from .conftest import (
    DEVICES_SENSOR,
    NEW_MAC,
    FakeNmap,
    add_new_host,
    entry_with_phones,
    make_phone,
    rescan,
    setup_entry,
)

PAGE = "/config/integrations/integration/network_scanner"


async def test_alert_sent(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """A new unknown device notifies each chosen phone, with a Name it reply."""
    phone_id, calls = phone
    config_entry = entry_with_phones(config_entry, [phone_id])
    await setup_entry(hass, config_entry)
    assert calls == []

    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    entry_id = config_entry.entry_id
    assert [call.data for call in calls] == [
        {
            "title": "New device on your network",
            "message": "Espressif Inc. · 192.168.1.47\n24:0A:C4:12:34:56",
            "data": {
                "tag": f"network_scanner_{entry_id}_240AC4123456",
                "url": PAGE,
                "clickAction": PAGE,
                "actions": [
                    {
                        "action": f"NETWORK_SCANNER_NAME_{entry_id}_240AC4123456",
                        "title": "Name it",
                        "behavior": "textInput",
                        "textInputButtonTitle": "Save",
                        "textInputPlaceholder": "Device name",
                    },
                    {
                        "action": f"NETWORK_SCANNER_IGNORE_{entry_id}_240AC4123456",
                        "title": "Ignore",
                    },
                ],
            },
        }
    ]


async def test_alert_message_uses_ha_name(
    hass: HomeAssistant, integration: None
) -> None:
    """A device Home Assistant knows is shown by its Home Assistant name first."""
    assert alert_message(
        hass,
        {
            "ha_name": "Living room light",
            "vendor": "Espressif Inc.",
            "hostname": "",
            "ip": "192.168.1.47",
            "mac": "24:0A:C4:12:34:56",
        },
    ) == ("Living room light · Espressif Inc. · 192.168.1.47\n24:0A:C4:12:34:56")


async def test_alert_message_with_hostname(
    hass: HomeAssistant, integration: None
) -> None:
    """The hostname sits between the vendor and the IP address when there is one."""
    assert alert_message(
        hass,
        {
            "vendor": "Apple",
            "hostname": "Annas-iPhone",
            "ip": "192.168.1.23",
            "mac": "AA:BB:CC:00:00:23",
        },
    ) == ("Apple · Annas-iPhone · 192.168.1.23\nAA:BB:CC:00:00:23")


async def test_no_phones_no_alert(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """Without chosen phones, nothing is sent."""
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert phone[1] == []


async def test_missing_phone_skipped(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """A chosen phone that no longer exists is skipped; the others still get it."""
    config_entry = entry_with_phones(config_entry, ["gone", phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert len(phone[1]) == 1
    assert hass.states.get(DEVICES_SENSOR).state == "4"


async def test_notify_error_logged(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A phone whose alert fails is logged, and the other phones still get theirs."""
    broken_id, _ = make_phone(hass, "Old iPad", HomeAssistantError("offline"))
    config_entry = entry_with_phones(config_entry, [broken_id, phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert len(phone[1]) == 1
    assert "offline" in caplog.text
    assert hass.states.get(DEVICES_SENSOR).state == "4"


def test_parse_action_id() -> None:
    """Action IDs round-trip; anything else isn't ours."""
    assert parse_action_id(action_id("01JABC", NEW_MAC)) == ("01JABC", NEW_MAC)
    assert parse_action_id("OTHER_ACTION") is None
    assert parse_action_id("NETWORK_SCANNER_NAME_01JABC_nothex") is None
    assert parse_action_id("NETWORK_SCANNER_NAME_240AC4123456") is None
    assert parse_action_id(None) is None


async def test_clear_alerts(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """Clearing removes the device's new and back alerts from every chosen phone."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    await async_clear_alerts(hass, config_entry, NEW_MAC)
    tag = f"network_scanner_{config_entry.entry_id}_240AC4123456"
    assert [call.data for call in phone[1][-2:]] == [
        {"message": "clear_notification", "data": {"tag": tag}},
        {"message": "clear_notification", "data": {"tag": f"{tag}_b"}},
    ]


async def test_phone_lookup_avoids_deprecated_config_entries(
    hass: HomeAssistant, phone: tuple[str, list[ServiceCall]]
) -> None:
    """Finding a phone's notify action never reads DeviceEntry.config_entries.

    Home Assistant 2026.10 warns custom integrations that read it, and it's
    expected to be removed in 2027.10.
    """

    def _deprecated(self: dr.DeviceEntry) -> None:
        raise AssertionError("read DeviceEntry.config_entries")

    with patch.object(dr.DeviceEntry, "config_entries", property(_deprecated)):
        assert notify_service_for_device(hass, phone[0]) == "mobile_app_pixel_8"
        assert notify_service_for_device(hass, "gone") is None


def test_alert_tag_fits_ios_limit() -> None:
    """Tags fit iOS's 64-byte limit, even for entries with older 32-character IDs."""
    assert len(alert_tag("0123456789abcdef0123456789abcdef", NEW_MAC).encode()) <= 64


async def test_unexpected_error_does_not_stop_other_phones(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Any error from one phone is logged, and the phones after it still get alerts."""
    broken_id, _ = make_phone(hass, "Old iPad", ValueError("bad relay reply"))
    config_entry = entry_with_phones(config_entry, [broken_id, phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert len(phone[1]) == 1
    assert "bad relay reply" in caplog.text
    assert hass.states.get(DEVICES_SENSOR).state == "4"


async def test_clearing_sends_both_clears_together(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """The new-device and back alert clears go out at the same time, not in turn."""
    app_entry = MockConfigEntry(domain="mobile_app", data={"device_name": "Slow"})
    app_entry.add_to_hass(hass)
    slow = dr.async_get(hass).async_get_or_create(
        config_entry_id=app_entry.entry_id, identifiers={("mobile_app", "Slow")}
    )
    started: list[str] = []
    release = asyncio.Event()

    async def slow_notify(call: ServiceCall) -> None:
        started.append(call.data["data"]["tag"])
        await release.wait()

    hass.services.async_register("notify", "mobile_app_slow", slow_notify)
    config_entry = entry_with_phones(config_entry, [slow.id])
    await setup_entry(hass, config_entry)
    task = hass.async_create_task(async_clear_alerts(hass, config_entry, NEW_MAC))
    for _ in range(10):
        await asyncio.sleep(0)
    assert len(started) == 2
    release.set()
    await task
