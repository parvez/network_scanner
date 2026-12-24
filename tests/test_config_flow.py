"""Tests for the Network Scanner config, reconfigure and options flows."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import device_registry as dr

from custom_components.network_scanner.config_flow import _async_suggest_ip_range
from custom_components.network_scanner.const import (
    CONF_BACK_ALERT_AFTER,
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IGNORED_DEVICES,
    CONF_INACTIVE_AFTER,
    CONF_IP_RANGE,
    CONF_NOTIFY_DEVICES,
    CONF_SCAN_INTERVAL,
    CONF_TRACKERS,
    DOMAIN,
)

from .conftest import (
    DEFAULT_HOSTS,
    IP_RANGE,
    NEW_MAC,
    FakeNmap,
    add_new_host,
    entry_with_phones,
    rescan,
    setup_entry,
)

# Imported before the autouse fixture replaces it on the module.
SUGGEST = _async_suggest_ip_range


def _adapter(
    address: str, prefix: int, *, default: bool = True, enabled: bool = True
) -> dict:
    return {
        "name": "eth0",
        "index": 1,
        "enabled": enabled,
        "auto": True,
        "default": default,
        "ipv4": [{"address": address, "network_prefix": prefix}],
        "ipv6": [],
    }


@pytest.mark.parametrize(
    ("adapters", "expected"),
    [
        ([_adapter("192.168.50.17", 24)], "192.168.50.0/24"),
        # Large networks are narrowed to the /24 around Home Assistant.
        ([_adapter("10.1.2.3", 8)], "10.1.2.0/24"),
        ([_adapter("172.16.5.9", 28)], "172.16.5.0/28"),
        (
            [_adapter("192.168.9.9", 24, default=False), _adapter("10.0.0.5", 24)],
            "10.0.0.0/24",
        ),
        ([_adapter("169.254.1.1", 16)], "192.168.1.0/24"),
        ([_adapter("192.168.9.9", 24, enabled=False)], "192.168.1.0/24"),
        ([], "192.168.1.0/24"),
    ],
)
async def test_suggested_ip_range(
    hass: HomeAssistant, adapters: list[dict], expected: str
) -> None:
    """The setup form suggests Home Assistant's own subnet."""
    with patch(
        "custom_components.network_scanner.config_flow.async_get_adapters",
        return_value=adapters,
    ):
        assert await SUGGEST(hass) == expected


async def test_suggested_ip_range_error(hass: HomeAssistant) -> None:
    """Problems reading adapters fall back to a common default."""
    with patch(
        "custom_components.network_scanner.config_flow.async_get_adapters",
        side_effect=OSError,
    ):
        assert await SUGGEST(hass) == "192.168.1.0/24"


async def test_user_flow(hass: HomeAssistant, fake_nmap: FakeNmap) -> None:
    """A valid range creates an entry with default options."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    # The detected subnet is offered as a suggestion.
    schema_keys = {str(key): key for key in result["data_schema"].schema}
    assert schema_keys[CONF_IP_RANGE].description == {"suggested_value": IP_RANGE}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_IP_RANGE: " 192.168.1.20/24  10.0.0.1-50 ",
            CONF_DEVICES: "bc:14:14:f1:81:1b;Brother Printer;Printer\n",
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "192.168.1.0/24 10.0.0.1-50"
    assert result["data"] == {CONF_IP_RANGE: "192.168.1.0/24 10.0.0.1-50"}
    assert result["options"] == {
        CONF_DEVICES: "bc:14:14:f1:81:1b;Brother Printer;Printer",
        CONF_SCAN_INTERVAL: 900,
        CONF_EXTRA_ARGUMENTS: "",
    }
    entry = result["result"]
    # The unique ID ignores order, so the same networks can't be added twice.
    assert entry.unique_id == "10.0.0.1-50 192.168.1.0/24"
    assert entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("user_input", "errors", "placeholders"),
    [
        ({CONF_IP_RANGE: "192.168.1"}, {CONF_IP_RANGE: "invalid_ip_range"}, {}),
        ({CONF_IP_RANGE: "10.0.0.0/8"}, {CONF_IP_RANGE: "ip_range_too_large"}, {}),
        (
            {
                CONF_IP_RANGE: IP_RANGE,
                CONF_DEVICES: "bc:14:14:f1:81:1b;Printer\nbad\n\nzz;Phone",
            },
            {CONF_DEVICES: "invalid_devices"},
            {"lines": "2, 4"},
        ),
        # Leading blank lines still count, so the numbers match the text box.
        (
            {CONF_IP_RANGE: IP_RANGE, CONF_DEVICES: "\n\nbad"},
            {CONF_DEVICES: "invalid_devices"},
            {"lines": "3"},
        ),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    user_input: dict[str, str],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """Invalid input shows an error and keeps what was typed; fixing it succeeds."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    assert result["description_placeholders"] == placeholders
    schema_keys = {str(key): key for key in result["data_schema"].schema}
    assert schema_keys[CONF_IP_RANGE].description == {
        "suggested_value": user_input[CONF_IP_RANGE]
    }

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: IP_RANGE}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_already_configured(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """The same range can't be added twice, even written differently."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "192.168.1.99/24"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_user_flow_already_configured_other_order(
    hass: HomeAssistant, fake_nmap: FakeNmap
) -> None:
    """The same networks in a different order count as the same range."""
    MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id="10.0.0.0/24 192.168.1.0/24",
        data={CONF_IP_RANGE: "192.168.1.0/24 10.0.0.0/24"},
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.0.0.0/24 192.168.1.0/24"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_user_flow_overlapping_range(
    hass: HomeAssistant, fake_nmap: FakeNmap
) -> None:
    """Adding a range another entry already covers asks for confirmation first.

    This is what happens when someone upgrading from 1.x follows the YAML
    notice's "set up the integration" link although their entry was migrated.
    """
    MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title="Network Scanner",
        unique_id="10.100.1.1-255",
        data={CONF_IP_RANGE: "10.100.1.1-255"},
    ).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.100.1.0/24"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm_overlap"
    assert result["description_placeholders"] == {
        "ip_range": "10.100.1.0/24",
        "entries": "Network Scanner (10.100.1.1-255)",
    }
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_IP_RANGE: "10.100.1.0/24"}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 2


async def test_user_flow_separate_ranges_need_no_confirmation(
    hass: HomeAssistant, fake_nmap: FakeNmap
) -> None:
    """Ranges that don't share addresses are added straight away."""
    for unique_id, ip_range in (
        ("10.100.1.0/25", "10.100.1.0/25"),
        # 1.x ranges 2.0 can't parse are ignored, not treated as overlapping.
        (None, "router.lan"),
    ):
        MockConfigEntry(
            domain=DOMAIN,
            version=2,
            title=ip_range,
            unique_id=unique_id,
            data={CONF_IP_RANGE: ip_range},
        ).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.100.1.128-255"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_nmap_missing(hass: HomeAssistant, fake_nmap: FakeNmap) -> None:
    """Setup stops with a clear reason when nmap isn't installed."""
    fake_nmap.installed = False
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: IP_RANGE}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "nmap_not_found"


async def test_reconfigure(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Changing the range updates data, unique ID and title, then rescans."""
    await setup_entry(hass, config_entry)
    fake_nmap.scans.clear()

    result = await config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "not a range"}
    )
    assert result["errors"] == {CONF_IP_RANGE: "invalid_ip_range"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.0.0.0/24"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == {CONF_IP_RANGE: "10.0.0.0/24"}
    assert config_entry.unique_id == "10.0.0.0/24"
    assert config_entry.title == "10.0.0.0/24"
    assert config_entry.state is ConfigEntryState.LOADED
    assert fake_nmap.scans[-1][0] == "10.0.0.0/24"


async def test_reconfigure_keeps_custom_title(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A title the user changed is left alone."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(config_entry, title="Home LAN")
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.0.0.0/24"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.title == "Home LAN"


async def test_reconfigure_same_range(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Saving the current range again is allowed."""
    await setup_entry(hass, config_entry)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: IP_RANGE}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.unique_id == IP_RANGE


async def test_reconfigure_to_existing_range(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A range already used by another entry is refused."""
    other = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title="10.0.0.0/24",
        unique_id="10.0.0.0/24",
        data={CONF_IP_RANGE: "10.0.0.0/24"},
    )
    other.add_to_hass(hass)
    await setup_entry(hass, config_entry)

    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.0.0.0/24"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert config_entry.data == {CONF_IP_RANGE: IP_RANGE}


async def test_reconfigure_overlapping_range(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Changing to a range another entry covers asks first; its own range doesn't count."""
    MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title="Office",
        unique_id="10.0.0.0/24",
        data={CONF_IP_RANGE: "10.0.0.0/24"},
    ).add_to_hass(hass)
    await setup_entry(hass, config_entry)

    # Widening its own range (192.168.1.0/24 -> 192.168.0.0/23) isn't an overlap.
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "192.168.0.0/23"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["reason"] == "reconfigure_successful"

    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_IP_RANGE: "10.0.0.128/25"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm_overlap"
    assert result["description_placeholders"]["entries"] == "Office (10.0.0.0/24)"
    assert config_entry.data == {CONF_IP_RANGE: "192.168.0.0/23"}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == {CONF_IP_RANGE: "10.0.0.128/25"}


async def test_options_flow(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Saving options stores them and reloads with the new settings."""
    await setup_entry(hass, config_entry)
    coordinator_before = config_entry.runtime_data

    result = await open_step(hass, config_entry, "settings")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "settings"
    schema_keys = {str(key): key for key in result["data_schema"].schema}
    assert schema_keys[CONF_DEVICES].description == {
        "suggested_value": "bc:14:14:f1:81:1b;Brother Printer;Printer"
    }

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_DEVICES: "aa:bb:cc:00:00:09;Phone;Mobile",
            CONF_SCAN_INTERVAL: 120.0,
            CONF_EXTRA_ARGUMENTS: " -T4  --host-timeout 5s ",
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        CONF_DEVICES: "aa:bb:cc:00:00:09;Phone;Mobile",
        CONF_SCAN_INTERVAL: 120,
        CONF_INACTIVE_AFTER: 1800,
        CONF_EXTRA_ARGUMENTS: "-T4  --host-timeout 5s",
        CONF_NOTIFY_DEVICES: [],
        CONF_IGNORED_DEVICES: "",
        CONF_BACK_ALERT_AFTER: 0,
        CONF_TRACKERS: True,
    }
    coordinator = config_entry.runtime_data
    assert coordinator is not coordinator_before
    assert coordinator.update_interval.total_seconds() == 120
    assert fake_nmap.scans[-1][1] == "-sn -T4 --host-timeout 5s"
    devices = hass.states.get("sensor.network_scanner_devices").attributes["devices"]
    assert {d["mac"]: d["name"] for d in devices}["AA:BB:CC:00:00:09"] == "Phone"


async def test_options_flow_clear_fields(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Clearing the optional fields (the form omits them) stores empty values."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 900}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options == {
        CONF_DEVICES: "",
        CONF_SCAN_INTERVAL: 900,
        CONF_INACTIVE_AFTER: 1800,
        CONF_EXTRA_ARGUMENTS: "",
        CONF_NOTIFY_DEVICES: [],
        CONF_IGNORED_DEVICES: "",
        CONF_BACK_ALERT_AFTER: 0,
        CONF_TRACKERS: True,
    }


@pytest.mark.parametrize(
    ("user_input", "errors"),
    [
        (
            {CONF_DEVICES: "nonsense", CONF_SCAN_INTERVAL: 900},
            {CONF_DEVICES: "invalid_devices"},
        ),
        (
            {CONF_SCAN_INTERVAL: 900, CONF_EXTRA_ARGUMENTS: "-oN /config/x.txt"},
            {CONF_EXTRA_ARGUMENTS: "invalid_arguments"},
        ),
        (
            {CONF_SCAN_INTERVAL: 900, CONF_EXTRA_ARGUMENTS: "--host-timeout '5s"},
            {CONF_EXTRA_ARGUMENTS: "invalid_arguments"},
        ),
    ],
)
async def test_options_flow_errors(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    user_input: dict[str, str],
    errors: dict[str, str],
) -> None:
    """Invalid options are refused and nothing is saved."""
    await setup_entry(hass, config_entry)
    options_before = dict(config_entry.options)

    result = await open_step(hass, config_entry, "settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    assert config_entry.options == options_before


async def open_step(hass: HomeAssistant, entry: MockConfigEntry, step_id: str) -> dict:
    """Open Configure and pick a step from its menu."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["settings", "name_device", "forget_devices"]
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step_id}
    )


def selector_options(result: dict, field: str) -> list[dict[str, str]]:
    """Return the choices a form offers for a dropdown field."""
    for key, selector in result["data_schema"].schema.items():
        if str(key) == field:
            return selector.config["options"]
    raise AssertionError(f"No field {field}")


async def test_settings_saves_phones(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
) -> None:
    """The phones chosen for alerts are saved with the other settings."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 900, CONF_NOTIFY_DEVICES: [phone[0]]}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_NOTIFY_DEVICES] == [phone[0]]


async def test_name_device_step(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Name a new device lists unknown devices, newest first, and saves the name."""
    config_entry = entry_with_phones(config_entry, [phone[0]])
    await setup_entry(hass, config_entry)
    freezer.tick(60)
    fake_nmap.hosts = {"192.168.1.10": DEFAULT_HOSTS["192.168.1.10"]}
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)

    result = await open_step(hass, config_entry, "name_device")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "name_device"
    options = selector_options(result, "device")
    assert options[0] == {
        "value": NEW_MAC,
        "label": "Espressif Inc. · 192.168.1.47 · 24:0A:C4:12:34:56 · seen 0 seconds ago",
    }
    assert {option["value"] for option in options} == {
        NEW_MAC,
        "AA:BB:CC:00:00:01",
        "AA:BB:CC:00:00:09",
    }

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"device": NEW_MAC, "name": " Kitchen plug "}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_DEVICES] == (
        "bc:14:14:f1:81:1b;Brother Printer;Printer\n24:0A:C4:12:34:56;Kitchen plug"
    )
    assert config_entry.options[CONF_NOTIFY_DEVICES] == [phone[0]]
    assert phone[1][-1].data["message"] == "clear_notification"
    devices = hass.states.get("sensor.network_scanner_devices").attributes["devices"]
    assert {d["mac"]: d["name"] for d in devices}[NEW_MAC] == "Kitchen plug"


async def test_name_device_step_invalid_name(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A name that would break the device list is refused."""
    await setup_entry(hass, config_entry)
    options_before = dict(config_entry.options)
    result = await open_step(hass, config_entry, "name_device")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"device": "AA:BB:CC:00:00:09", "name": "a;b"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"name": "invalid_name"}
    assert config_entry.options == options_before


async def test_name_device_step_nothing_to_name(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """With every device named, there's nothing to offer."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_DEVICES: "bc:14:14:f1:81:1b;Printer\n"
            "aa:bb:cc:00:00:01;Router\n"
            "aa:bb:cc:00:00:09;Phone",
        },
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    result = await open_step(hass, config_entry, "name_device")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_unknown_devices"


async def test_name_device_step_does_not_wait_for_clearing(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Saving a name doesn't wait for phones to clear the alert."""
    app_entry = MockConfigEntry(domain="mobile_app", data={"device_name": "Slow"})
    app_entry.add_to_hass(hass)
    slow_phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=app_entry.entry_id, identifiers={("mobile_app", "slow")}
    )
    release = asyncio.Event()

    async def _slow_notify(call: ServiceCall) -> None:
        if call.data.get("message") == "clear_notification":
            await release.wait()

    hass.services.async_register("notify", "mobile_app_slow", _slow_notify)
    config_entry = entry_with_phones(config_entry, [slow_phone.id])
    await setup_entry(hass, config_entry)

    result = await open_step(hass, config_entry, "name_device")
    result = await asyncio.wait_for(
        hass.config_entries.options.async_configure(
            result["flow_id"], {"device": "AA:BB:CC:00:00:09", "name": "Phone"}
        ),
        timeout=2,
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_DEVICES].endswith("\nAA:BB:CC:00:00:09;Phone")

    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


async def _name_while_settings_open(
    hass: HomeAssistant, entry: MockConfigEntry
) -> dict:
    """Open Settings, then name a device elsewhere before the form is submitted."""
    result = await open_step(hass, entry, "settings")
    await hass.services.async_call(
        DOMAIN,
        "name_device",
        {"mac": "AA:BB:CC:00:00:09", "name": "Phone"},
        blocking=True,
    )
    return result


async def test_settings_keeps_name_saved_while_open(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Saving Settings unchanged keeps a name saved while the form was open."""
    await setup_entry(hass, config_entry)
    result = await _name_while_settings_open(hass, config_entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_DEVICES: "bc:14:14:f1:81:1b;Brother Printer;Printer",
            CONF_SCAN_INTERVAL: 120,
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_DEVICES] == (
        "bc:14:14:f1:81:1b;Brother Printer;Printer\nAA:BB:CC:00:00:09;Phone"
    )
    assert config_entry.options[CONF_SCAN_INTERVAL] == 120


async def test_settings_merges_name_saved_while_open(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Edits made in the form and a name saved meanwhile are both kept."""
    await setup_entry(hass, config_entry)
    result = await _name_while_settings_open(hass, config_entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_DEVICES: "bc:14:14:f1:81:1b;Office printer;Printer\n"
            "aa:bb:cc:00:00:01;Router",
            CONF_SCAN_INTERVAL: 900,
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_DEVICES] == (
        "bc:14:14:f1:81:1b;Office printer;Printer\n"
        "aa:bb:cc:00:00:01;Router\n"
        "AA:BB:CC:00:00:09;Phone"
    )


async def test_settings_edit_wins_over_name_saved_while_open(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """If the form also names that device, the form's name is kept."""
    await setup_entry(hass, config_entry)
    result = await _name_while_settings_open(hass, config_entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_DEVICES: "bc:14:14:f1:81:1b;Brother Printer;Printer\n"
            "aa:bb:cc:00:00:09;Ana's phone;Phone",
            CONF_SCAN_INTERVAL: 900,
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_DEVICES] == (
        "bc:14:14:f1:81:1b;Brother Printer;Printer\naa:bb:cc:00:00:09;Ana's phone;Phone"
    )


def suggested(result: dict) -> dict[str, object]:
    """Return the values a form shows when it opens."""
    return {
        str(key): (key.description or {}).get("suggested_value")
        for key in result["data_schema"].schema
    }


async def test_settings_show_seconds(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Settings shows both intervals in seconds, and saving unchanged keeps them."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_SCAN_INTERVAL] == 900
    assert suggested(result)[CONF_INACTIVE_AFTER] == 1800

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 900, CONF_INACTIVE_AFTER: 1800}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_SCAN_INTERVAL] == 900
    assert config_entry.options[CONF_INACTIVE_AFTER] == 1800


async def test_settings_save_seconds(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Seconds entered in Settings are stored as they are."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 300, CONF_INACTIVE_AFTER: 900}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_SCAN_INTERVAL] == 300
    assert config_entry.options[CONF_INACTIVE_AFTER] == 900
    assert config_entry.runtime_data.update_interval.total_seconds() == 300


async def test_settings_keep_odd_seconds(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """An interval that isn't whole minutes is shown and saved unchanged."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_SCAN_INTERVAL: 90}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_SCAN_INTERVAL] == 90
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 90, CONF_INACTIVE_AFTER: 1800}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_SCAN_INTERVAL] == 90


async def test_settings_inactive_after_minimum(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Mark inactive after can't be under 300 seconds."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_SCAN_INTERVAL: 900, CONF_INACTIVE_AFTER: 299}
        )


async def test_settings_suggest_grace_for_long_interval(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Without a chosen grace, Settings suggests twice a long scan interval."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_SCAN_INTERVAL: 3600}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_INACTIVE_AFTER] == 7200


async def test_settings_saves_ignored_and_back_alert(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Ignored devices and the back alert time are saved and used."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_BACK_ALERT_AFTER] == 0
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_SCAN_INTERVAL: 900,
            CONF_IGNORED_DEVICES: " aa:bb:cc:00:00:09;guest \n",
            CONF_BACK_ALERT_AFTER: 86400,
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_IGNORED_DEVICES] == "aa:bb:cc:00:00:09;guest"
    assert config_entry.options[CONF_BACK_ALERT_AFTER] == 86400
    assert config_entry.runtime_data.ignored == {"AA:BB:CC:00:00:09"}


async def test_settings_turn_trackers_off(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """Create presence trackers shows on until changed, and turning it off sticks."""
    await setup_entry(hass, config_entry)
    assert hass.states.get("device_tracker.brother_printer") is not None
    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_TRACKERS] is True
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 900, CONF_TRACKERS: False}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_TRACKERS] is False
    assert hass.states.get("device_tracker.brother_printer") is None

    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_TRACKERS] is False


async def test_settings_rejects_invalid_ignored_line(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A line that isn't a MAC address is an error, with its number."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SCAN_INTERVAL: 900, CONF_IGNORED_DEVICES: "aa:bb:cc:00:00:09\nguest"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_IGNORED_DEVICES: "invalid_ignored"}
    assert result["description_placeholders"]["ignored_lines"] == "2"


async def test_settings_keeps_device_ignored_while_open(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """A device ignored from a phone while Settings was open stays ignored."""
    await setup_entry(hass, config_entry)
    result = await open_step(hass, config_entry, "settings")
    await hass.services.async_call(
        DOMAIN, "ignore_device", {"mac": "AA:BB:CC:00:00:09"}, blocking=True
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 900}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_IGNORED_DEVICES] == "AA:BB:CC:00:00:09"
