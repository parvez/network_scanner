"""Tests for ignoring devices and back-after-a-while alerts."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError

from custom_components.network_scanner.alerts import ignore_action_id
from custom_components.network_scanner.const import (
    CONF_BACK_ALERT_AFTER,
    CONF_IGNORED_DEVICES,
    DOMAIN,
)

from .conftest import (
    NEW_MAC,
    FakeNmap,
    add_new_host,
    entry_with_phones,
    rescan,
    setup_entry,
)
from .test_activity import leave_and_return
from .test_config_flow import open_step, selector_options
from .test_presence import PHONE, active, setup_with_options

PAGE = "/config/integrations/integration/network_scanner"


def back_alerts(calls: list[ServiceCall]) -> list[dict]:
    """Return the back-after-a-while alerts among a phone's notifications."""
    return [c.data for c in calls if c.data.get("title") == "Back on your network"]


async def test_back_alert_sent_when_away_long_enough(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device back after at least the chosen time alerts the phones."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_with_options(hass, config_entry, **{CONF_BACK_ALERT_AFTER: 3600})
    await leave_and_return(hass, config_entry, fake_nmap, freezer)
    entry_id = config_entry.entry_id
    assert back_alerts(phone[1]) == [
        {
            "title": "Back on your network",
            "message": (
                "Brother Printer, after 1 h\nBrother · 192.168.1.10\nBC:14:14:F1:81:1B"
            ),
            "data": {
                "tag": f"network_scanner_{entry_id}_BC1414F1811B_b",
                "url": PAGE,
                "clickAction": PAGE,
            },
        }
    ]


async def test_no_back_alert_when_off(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Back alerts are off unless a time is chosen."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    await leave_and_return(hass, config_entry, fake_nmap, freezer)
    assert back_alerts(phone[1]) == []


async def test_no_back_alert_when_short(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device away for less than the chosen time doesn't alert."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_with_options(hass, config_entry, **{CONF_BACK_ALERT_AFTER: 7200})
    await leave_and_return(hass, config_entry, fake_nmap, freezer)
    assert back_alerts(phone[1]) == []


async def test_ignore_button_ignores_and_clears(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """Ignore on the alert hides the device at once and clears its alert."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    assert NEW_MAC in {d["mac"] for d in active(hass)}

    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": ignore_action_id(config_entry.entry_id, NEW_MAC)},
    )
    await hass.async_block_till_done()
    assert config_entry.options[CONF_IGNORED_DEVICES] == NEW_MAC
    assert NEW_MAC not in {d["mac"] for d in active(hass)}
    assert phone[1][-1].data["message"] == "clear_notification"


async def test_ignore_device_action(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """The ignore_device action adds the device to the list and hides it."""
    await setup_with_options(hass, config_entry, **{CONF_IGNORED_DEVICES: "# guests"})
    await hass.services.async_call(
        DOMAIN, "ignore_device", {"mac": "aa-bb-cc-00-00-09"}, blocking=True
    )
    await hass.async_block_till_done()
    assert config_entry.options[CONF_IGNORED_DEVICES] == f"# guests\n{PHONE}"
    assert PHONE not in {d["mac"] for d in active(hass)}


async def test_ignore_device_action_invalid_mac(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A MAC that isn't valid is refused."""
    await setup_entry(hass, config_entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "ignore_device", {"mac": "nope"}, blocking=True
        )


async def test_ignored_hidden_from_name_device_list(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Name a new device doesn't offer ignored devices."""
    await setup_with_options(hass, config_entry, **{CONF_IGNORED_DEVICES: PHONE})
    result = await open_step(hass, config_entry, "name_device")
    options = selector_options(result, "device")
    assert PHONE not in {option["value"] for option in options}
    assert options


async def test_ignored_device_left_alone_after_ignoring(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device ignored while active fires nothing when it leaves later."""
    await setup_entry(hass, config_entry)
    await hass.services.async_call(
        DOMAIN, "ignore_device", {"mac": PHONE}, blocking=True
    )
    events: list = []
    hass.bus.async_listen("network_scanner_device_left", events.append)
    del fake_nmap.hosts["192.168.1.9"]
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert events == []


async def test_back_alert_for_unknown_device_without_vendor(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    freezer: FrozenDateTimeFactory,
) -> None:
    """An unnamed device with no vendor is still identifiable by its MAC."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_with_options(hass, config_entry, **{CONF_BACK_ALERT_AFTER: 3600})
    device = fake_nmap.hosts.pop("192.168.1.9")
    freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    fake_nmap.hosts["192.168.1.9"] = device
    freezer.tick(timedelta(minutes=30))
    await rescan(hass, config_entry)
    assert [alert["message"] for alert in back_alerts(phone[1])] == [
        f"Unknown device, after 1 h\n192.168.1.9\n{PHONE}"
    ]
