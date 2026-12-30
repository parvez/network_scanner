"""Following Bluetooth devices over time."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.network_scanner.bluetooth import _STATE, async_nearby
from custom_components.network_scanner.bluetooth_tracking import (
    MAX_KINDS,
    BluetoothTracking,
    tracks_bluetooth,
)
from custom_components.network_scanner.const import (
    CONF_BLUETOOTH_DEVICES,
    CONF_BLUETOOTH_IGNORED,
    CONF_BLUETOOTH_KINDS,
    CONF_BLUETOOTH_TRACKING,
    CONF_DEVICES,
    CONF_IGNORED_DEVICES,
    CONF_IP_RANGE,
    CONF_TRACKERS,
    DOMAIN,
    MAX_ACTIVITY,
)
from custom_components.network_scanner.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.network_scanner.scanner import KnownDevice

from .bluetooth_data import ADDRESS, AIRTAG_KEY, heard, info
from .conftest import FakeNmap, setup_entry

SENSOR = "sensor.network_scanner_bluetooth_devices"
ACTIVITY = "sensor.network_scanner_bluetooth_activity"
OTHER = "00:1A:7D:00:00:02"


def device(address: str = ADDRESS, **changes: Any) -> dict[str, Any]:
    """Return a device with a public address, as the bluetooth module gives it."""
    return {
        "address": address,
        "name": "",
        "public": True,
        "types": [],
        "likely": False,
        "companies": ["Raspberry Pi Foundation"],
        "group": "||Raspberry Pi Foundation|",
        **changes,
    }


def airtags(count: int) -> list[dict[str, Any]]:
    """Return this many AirTags."""
    return [
        device(f"D0:00:00:00:00:{n:02X}", public=False, group=AIRTAG_KEY)
        for n in range(count)
    ]


class Clock:
    """Runs a tracking minute by minute."""

    def __init__(self, tracking: BluetoothTracking, freezer: Any) -> None:
        self.tracking = tracking
        self.freezer = freezer

    def run(self, minutes: int, *nearby: dict[str, Any]) -> None:
        """Let these devices be heard every minute."""
        for _ in range(minutes):
            self.freezer.tick(60)
            now = dt_util.utcnow()
            self.tracking.record(
                [{"heard": now.timestamp(), **found} for found in nearby], now
            )

    @property
    def events(self) -> list[tuple[Any, ...]]:
        """Return the activity, oldest first."""
        return [
            (entry["event"], entry["types"][0], entry["from"], entry["to"])
            if entry["event"] == "count"
            else (entry["event"], entry["mac"])
            for entry in reversed(self.tracking.activity)
        ]


@pytest.fixture
def tracking(hass: HomeAssistant) -> BluetoothTracking:
    """A tracking that has heard nothing yet."""
    return BluetoothTracking(hass, "entry", {}, set())


@pytest.fixture
def clock(tracking: BluetoothTracking, freezer: FrozenDateTimeFactory) -> Clock:
    """The tracking after its first minutes, which aren't activity."""
    clock = Clock(tracking, freezer)
    clock.run(11)
    return clock


def test_what_is_there_at_first_is_not_new(
    tracking: BluetoothTracking, freezer: FrozenDateTimeFactory
) -> None:
    """Turning tracking on doesn't fill the activity."""
    clock = Clock(tracking, freezer)
    clock.run(5, *airtags(2))
    clock.run(15, device(), *airtags(2))
    assert clock.events == []
    assert [found["mac"] for found in tracking.active] == [ADDRESS]
    assert tracking.count(AIRTAG_KEY) == 2


def test_new_left_and_back(clock: Clock) -> None:
    """A device with a public address is followed by itself."""
    clock.run(1, device())
    assert clock.events == [("new", ADDRESS)]
    clock.run(9)
    assert clock.tracking.is_active(ADDRESS)
    clock.run(1)
    assert not clock.tracking.is_active(ADDRESS)
    [gone] = clock.tracking.inactive
    assert gone["status"] == "inactive"
    assert gone["vendor"] == "Raspberry Pi Foundation"
    assert gone["last_seen"] == gone["first_seen"]
    clock.run(20)
    clock.run(2, device(types=["Computer"], likely=True))
    assert clock.events == [("new", ADDRESS), ("left", ADDRESS), ("back", ADDRESS)]
    assert clock.tracking.activity[0]["away"] == 31 * 60
    [found] = clock.tracking.active
    assert found["last_seen"] is None
    assert found["types"] == ["Computer"]
    assert len(found["online_periods"]) == 2
    # What an earlier message said is kept.
    clock.run(1, device(companies=[]))
    assert clock.tracking.active[0]["types"] == ["Computer"]
    assert clock.tracking.active[0]["vendor"] == "Raspberry Pi Foundation"


def test_nothing_changes_while_a_device_stays(clock: Clock) -> None:
    """Otherwise Home Assistant would save a state every minute."""
    clock.run(1, device(), *airtags(1))
    before = clock.tracking.active, clock.tracking.kinds
    clock.run(5, device(), *airtags(1))
    assert (clock.tracking.active, clock.tracking.kinds) == before


def test_history_is_for_a_day(clock: Clock) -> None:
    """Older periods aren't shown."""
    clock.run(1, device())
    clock.run(24 * 60 + 5)
    assert clock.tracking.inactive[0]["online_periods"] == []


def test_counts(clock: Clock) -> None:
    """Devices whose address changes are counted, even if there is one."""
    clock.run(1, *airtags(1))
    assert clock.tracking.active == clock.tracking.inactive == []
    [kind] = clock.tracking.kinds
    assert kind == {
        "key": AIRTAG_KEY,
        "name": "",
        "types": ["AirTag"],
        "vendor": "Apple, Inc.",
        "services": "",
        "likely": False,
        "count": 1,
        "last_seen": None,
    }
    clock.run(9, *airtags(1))
    assert clock.events == []
    clock.run(1, *airtags(1))
    assert clock.events == [("count", "AirTag", 0, 1)]
    # A short change isn't activity, but the count follows it.
    clock.run(5, *airtags(3))
    assert clock.tracking.count(AIRTAG_KEY) == 3
    clock.run(5, *airtags(1))
    clock.run(11, *airtags(2))
    assert clock.events[1:] == [("count", "AirTag", 1, 2)]
    clock.run(11)
    assert clock.events[2:] == [("count", "AirTag", 2, 0)]
    [kind] = clock.tracking.kinds
    assert kind["count"] == 0
    assert kind["last_seen"] is not None


def test_replaced_address_counts_once(clock: Clock) -> None:
    """The old address stops being counted a few minutes after its last message."""
    first, second = airtags(2)
    clock.run(1, first)
    old = dt_util.utcnow().timestamp()
    clock.run(2, {**first, "heard": old}, second)
    assert clock.tracking.count(AIRTAG_KEY) == 2
    clock.run(1, {**first, "heard": old}, second)
    assert clock.tracking.count(AIRTAG_KEY) == 1


def test_counted_before_it_is_followed(clock: Clock) -> None:
    """A device whose address turns out to be public is in one place only."""
    clock.run(15, device(public=False))
    assert len(clock.tracking.kinds) == 1
    clock.run(15, device())
    assert clock.tracking.kinds == []
    assert [found["mac"] for found in clock.tracking.active] == [ADDRESS]
    events = [entry["event"] for entry in clock.tracking.activity]
    assert events == ["new", "count"]


async def test_public_address_after_a_restart(
    hass: HomeAssistant, clock: Clock
) -> None:
    """Followed devices stay followed, whatever the first message says."""
    clock.run(1, device())
    await clock.tracking.async_stop()
    hass.data.pop(_STATE, None)
    await BluetoothTracking(hass, "entry", {}, set()).async_load()
    with heard(hass, [info(ADDRESS, details={"props": {}})]):
        [found] = (await async_nearby(hass))["devices"]
    assert found["public"]


FIXED = "FD:1A:3D:32:EA:FA"
BIKE = {"name": "Bike", "group": "Bike|Bicycle||", "companies": []}


def test_named_random_address_is_followed(clock: Clock) -> None:
    """With a name it's followed, and not counted. It didn't leave or arrive."""
    bike = device(FIXED, public=False, **BIKE)
    clock.run(15, bike)
    assert clock.tracking.active == []
    before = clock.events
    clock.tracking.async_apply(known_devices={FIXED: KnownDevice("My bike", "")})
    clock.run(15, bike)
    [found] = clock.tracking.active
    assert (found["name"], found["own_name"]) == ("My bike", "Bike")
    assert clock.tracking.kinds == []
    assert clock.events == before
    clock.run(11)
    assert clock.events == [*before, ("left", FIXED)]
    clock.run(1, bike)
    assert clock.events[-1] == ("back", FIXED)


def test_naming_one_of_a_kind(clock: Clock) -> None:
    """The others are still counted, and nothing says that one left."""
    tags = airtags(3)
    clock.run(15, *tags)
    before = clock.events
    clock.tracking.async_apply(
        known_devices={tags[0]["address"]: KnownDevice("Keys", "")}
    )
    clock.run(15, *tags)
    assert clock.tracking.count(AIRTAG_KEY) == 2
    assert clock.events == before
    # The named one doesn't hide that the others left.
    clock.run(15, tags[0])
    assert clock.events == [*before, ("count", "AirTag", 2, 0)]
    assert [kind["key"] for kind in clock.tracking.kinds] == [AIRTAG_KEY]


def test_name_added_before_it_is_heard(clock: Clock) -> None:
    """It was never counted, so the count of its kind stays right."""
    tags = airtags(3)
    clock.run(15, *tags[1:])
    before = clock.events
    clock.tracking.async_apply(
        known_devices={tags[0]["address"]: KnownDevice("Keys", "")}
    )
    clock.run(15, *tags)
    assert clock.tracking.count(AIRTAG_KEY) == 2
    assert clock.events == before


async def test_named_random_address_after_a_restart(
    hass: HomeAssistant, clock: Clock
) -> None:
    """It stays random, and without its name it's counted again."""
    names = {FIXED: KnownDevice("My bike", "")}
    bike = device(FIXED, public=False, **BIKE)
    clock.tracking.async_apply(known_devices=names)
    clock.run(1, bike)
    clock.run(11)
    await clock.tracking.async_stop()
    hass.data.pop(_STATE, None)
    again = BluetoothTracking(hass, "entry", names, set())
    await again.async_load()
    assert [found["name"] for found in again.inactive] == ["My bike"]
    with heard(hass, [info(FIXED, details={"props": {}})]):
        [found] = (await async_nearby(hass))["devices"]
    assert found["address_type"] is None

    clock.tracking = BluetoothTracking(hass, "entry", {}, set())
    await clock.tracking.async_load()
    assert clock.tracking.inactive == []
    assert clock.tracking.activity == []
    clock.run(1, bike)
    assert clock.tracking.active == []
    assert clock.tracking.count("Bike|Bicycle||") == 1


def test_unknown_kinds_are_not_activity(clock: Clock) -> None:
    """Nothing can be said about them."""
    strangers = [
        device(public=False, group="|||"),
        device(OTHER, public=False, group="||0x004C, 0x0075|"),
    ]
    clock.run(20, *strangers)
    assert clock.tracking.count("|||") == 1
    vendors = {kind["vendor"] for kind in clock.tracking.kinds}
    assert vendors == {"", "0x004C, 0x0075"}
    clock.run(20)
    assert clock.events == []
    assert clock.tracking.kinds == []


def test_forgets(clock: Clock) -> None:
    """Unnamed devices and kinds are forgotten after a week; named ones stay."""
    clock.tracking.async_apply(known_devices={OTHER: KnownDevice("Scale", "")})
    clock.run(1, device(), device(OTHER), *airtags(1))
    clock.run(11)
    clock.freezer.tick(timedelta(days=7))
    clock.run(1)
    assert [found["name"] for found in clock.tracking.inactive] == ["Scale"]
    assert clock.tracking.kinds == []


def test_limits(clock: Clock) -> None:
    """A busy street doesn't fill the memory."""
    many = [
        device(
            f"D0:00:00:00:{n >> 8:02X}:{n & 255:02X}", public=False, group=f"n{n}|||"
        )
        for n in range(MAX_KINDS + 50)
    ]
    clock.run(1, *many)
    assert len(clock.tracking.kinds) == MAX_KINDS
    # Counts can't push the followed devices out of the activity.
    clock.run(1, device())
    for n in range(MAX_ACTIVITY + 5):
        clock.run(11, device(), *airtags(1 + n % 2))
    entries = clock.tracking.activity
    assert entries[-1]["event"] == "new"
    assert sum(entry["event"] == "count" for entry in entries) == MAX_ACTIVITY


def test_names_and_ignored(clock: Clock) -> None:
    """Names win from the ignored list."""
    clock.run(1, device(), device(OTHER))
    clock.tracking.async_apply(ignored={ADDRESS, OTHER})
    assert clock.tracking.active == []
    assert clock.events == []
    clock.tracking.async_apply(known_devices={ADDRESS: KnownDevice("Pi", "Computer")})
    [found] = clock.tracking.active
    assert (found["name"], found["type"]) == ("Pi", "Computer")
    assert clock.events == [("new", ADDRESS)]
    clock.tracking.async_apply(
        known_devices={"11:22:33:44:55:66": KnownDevice("Never heard", "")}
    )
    [never] = clock.tracking.inactive
    assert (never["name"], never["first_seen"]) == ("Never heard", None)


async def test_restart(clock: Clock, hass: HomeAssistant) -> None:
    """After a restart nothing looks new, back or gone until there was time to hear it."""
    clock.run(15, device(), device(OTHER), *airtags(2))
    before = clock.events
    await clock.tracking.async_stop()

    again = BluetoothTracking(hass, "entry", {}, set())
    await again.async_load()
    clock.tracking = again
    assert clock.events == before
    clock.freezer.tick(timedelta(hours=8))
    clock.run(9, device(), *airtags(2))
    assert again.is_active(OTHER)
    assert clock.events == before
    # It isn't known whether it was there during those hours.
    [period, _] = again.active[0]["online_periods"]
    assert period[1] < again.active[0]["online_since"]
    clock.run(3, device(), *airtags(2))
    assert clock.events == [*before, ("left", OTHER)]


async def test_adapter_that_stops(
    clock: Clock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Without an adapter nothing is heard, which doesn't mean everything left."""
    clock.run(1, device())
    with heard(hass, [], scanners=0):
        await clock.tracking.async_update()
    assert not clock.tracking.listening
    freezer.tick(3600)
    clock.run(9)
    assert clock.tracking.listening
    assert clock.tracking.is_active(ADDRESS)
    clock.run(3)
    assert not clock.tracking.is_active(ADDRESS)


# The rest is about what Home Assistant shows of it.


@pytest.fixture
def entry(config_entry: MockConfigEntry) -> Callable[..., MockConfigEntry]:
    """Return an entry with tracking on."""

    def _entry(**options: Any) -> MockConfigEntry:
        return MockConfigEntry(
            domain=DOMAIN,
            version=2,
            title=config_entry.title,
            unique_id=config_entry.unique_id,
            data=dict(config_entry.data),
            options={
                **config_entry.options,
                CONF_BLUETOOTH_TRACKING: True,
                **options,
            },
        )

    return _entry


@pytest.fixture
def nearby(hass: HomeAssistant) -> Any:
    """What Home Assistant hears: a public device and two that aren't."""
    infos = [
        info(ADDRESS, public=True, name="Pi"),
        info("D0:00:00:00:00:01", name="Tag"),
        info("D0:00:00:00:00:02", name="Tag"),
    ]
    with (
        heard(hass, infos),
        patch(
            "custom_components.network_scanner.bluetooth.macwho.for_bluetooth",
            return_value=(None, "missing"),
        ),
        patch("custom_components.network_scanner.bluetooth.REUSE_SECONDS", -1),
    ):
        yield infos


async def test_off(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    nearby: Any,
) -> None:
    """Without an adapter or proxy there is no tracking."""
    await setup_entry(hass, config_entry)
    assert config_entry.runtime_data.bluetooth is None
    assert hass.states.get(SENSOR) is None


async def test_on_by_default(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    nearby: Any,
) -> None:
    """With an adapter the first entry tracks, until it's turned off."""
    MockConfigEntry(domain="bluetooth").add_to_hass(hass)
    await setup_entry(hass, config_entry)
    assert hass.states.get(SENSOR).state == "3"
    second = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={CONF_IP_RANGE: "10.0.0.0/24"},
        options=dict(config_entry.options),
    )
    await setup_entry(hass, second)
    assert second.runtime_data.bluetooth is None

    # The screen shows it as on, and turning it off doesn't start the second.
    menu = await hass.config_entries.options.async_init(config_entry.entry_id)
    form = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "bluetooth"}
    )
    [field] = [k for k in form["data_schema"].schema if k == CONF_BLUETOOTH_TRACKING]
    assert field.description["suggested_value"] is True
    await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_BLUETOOTH_TRACKING: False}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.runtime_data.bluetooth is None
    assert hass.states.get(SENSOR) is None
    assert not tracks_bluetooth(hass, second)


async def test_on_for_another_entry(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Turning it on for another entry replaces the default."""
    MockConfigEntry(domain="bluetooth").add_to_hass(hass)
    config_entry.add_to_hass(hass)
    assert tracks_bluetooth(hass, config_entry)
    second = MockConfigEntry(domain=DOMAIN, options={CONF_BLUETOOTH_TRACKING: True})
    second.add_to_hass(hass)
    assert tracks_bluetooth(hass, second)
    assert not tracks_bluetooth(hass, config_entry)


async def test_entities(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """Sensors for everything, for a picked kind, and a tracker for a named device."""
    config_entry = entry(
        **{
            CONF_BLUETOOTH_KINDS: ["Tag|||"],
            CONF_BLUETOOTH_DEVICES: f"{ADDRESS};My Pi;Computer",
        }
    )
    await setup_entry(hass, config_entry)
    state = hass.states.get(SENSOR)
    assert state.state == "3"
    assert [found["name"] for found in state.attributes["devices"]] == ["My Pi"]
    assert [(k["name"], k["count"]) for k in state.attributes["kinds"]] == [("Tag", 2)]
    assert hass.states.get(ACTIVITY).state == "unknown"
    assert hass.states.get("sensor.network_scanner_tag_nearby").state == "2"
    tracker = hass.states.get("device_tracker.my_pi")
    assert tracker.state == "home"
    assert tracker.attributes["source_type"] == "bluetooth_le"
    # The network's own sensor doesn't count them.
    assert hass.states.get("sensor.network_scanner_devices").state == "3"

    # It looks again every minute.
    nearby.append(info("D0:00:00:00:00:03", name="Tag"))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.network_scanner_tag_nearby").state == "3"

    # Without trackers, kinds or tracking the entities go away.
    registry = er.async_get(hass)
    options = {**config_entry.options, CONF_TRACKERS: False, CONF_BLUETOOTH_KINDS: []}
    hass.config_entries.async_update_entry(config_entry, options=options)
    await hass.config_entries.async_reload(config_entry.entry_id)
    assert registry.async_get("device_tracker.my_pi") is None
    assert registry.async_get("sensor.network_scanner_tag_nearby") is None
    assert registry.async_get(SENSOR) is not None
    options[CONF_BLUETOOTH_TRACKING] = False
    hass.config_entries.async_update_entry(config_entry, options=options)
    await hass.config_entries.async_reload(config_entry.entry_id)
    assert registry.async_get(SENSOR) is None
    assert registry.async_get("sensor.network_scanner_devices") is not None


async def test_name_and_ignore(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """The actions find the right list by themselves."""
    nearby.append(info(OTHER, public=True))
    config_entry = entry()
    await setup_entry(hass, config_entry)
    before = dict(config_entry.options)
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": ADDRESS, "name": "My Pi"}, blocking=True
    )
    await hass.services.async_call(
        DOMAIN, "ignore_device", {"mac": OTHER}, blocking=True
    )
    await hass.async_block_till_done()
    assert config_entry.options[CONF_BLUETOOTH_DEVICES] == f"{ADDRESS};My Pi"
    assert OTHER in config_entry.options[CONF_BLUETOOTH_IGNORED]
    assert config_entry.options[CONF_DEVICES] == before[CONF_DEVICES]
    assert CONF_IGNORED_DEVICES not in config_entry.options
    [found] = hass.states.get(SENSOR).attributes["devices"]
    assert found["name"] == "My Pi"
    assert hass.states.get("device_tracker.my_pi").state == "home"


async def test_name_a_random_address(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """It goes in the Bluetooth list, and is followed right away."""
    config_entry = entry()
    await setup_entry(hass, config_entry)
    before = dict(config_entry.options)
    # One that was heard after the last look can be named too.
    nearby.append(info(FIXED, name="Bike"))
    for mac, name in (("D0:00:00:00:00:01", "Keys"), (FIXED, "My bike")):
        await hass.services.async_call(
            DOMAIN, "name_device", {"mac": mac, "name": name}, blocking=True
        )
    await hass.async_block_till_done()
    assert config_entry.options[CONF_BLUETOOTH_DEVICES].splitlines() == [
        "D0:00:00:00:00:01;Keys",
        f"{FIXED};My bike",
    ]
    assert config_entry.options[CONF_DEVICES] == before[CONF_DEVICES]
    state = hass.states.get(SENSOR)
    assert state.state == "4"
    assert {found["name"] for found in state.attributes["devices"]} == {
        "Unknown Device",
        "Keys",
        "My bike",
    }
    assert [(k["name"], k["count"]) for k in state.attributes["kinds"]] == [("Tag", 1)]
    assert hass.states.get("device_tracker.my_bike").state == "home"

    # It keeps its list while it's away.
    nearby.pop()
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": FIXED, "name": "Old bike"}, blocking=True
    )
    assert f"{FIXED};Old bike" in config_entry.options[CONF_BLUETOOTH_DEVICES]
    assert config_entry.options[CONF_DEVICES] == before[CONF_DEVICES]


async def test_random_address_is_named_where_it_is_heard(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """With several networks, the one that follows Bluetooth gets the name."""
    config_entry = entry()
    await setup_entry(hass, config_entry)
    second = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={CONF_IP_RANGE: "10.0.0.0/24"},
        options={CONF_BLUETOOTH_TRACKING: False},
    )
    await setup_entry(hass, second)
    await hass.services.async_call(
        DOMAIN,
        "name_device",
        {"mac": "D0:00:00:00:00:01", "name": "Keys"},
        blocking=True,
    )
    assert "Keys" in config_entry.options[CONF_BLUETOOTH_DEVICES]
    assert CONF_DEVICES not in second.options


async def test_device_on_both(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """A device with the same address on the network gets the name in both lists."""
    nearby.append(info("AA:BB:CC:00:00:01", public=True))
    config_entry = entry()
    await setup_entry(hass, config_entry)
    await hass.services.async_call(
        DOMAIN,
        "name_device",
        {"mac": "AA:BB:CC:00:00:01", "name": "Router"},
        blocking=True,
    )
    assert "Router" in config_entry.options[CONF_DEVICES]
    assert "Router" in config_entry.options[CONF_BLUETOOTH_DEVICES]


async def test_settings(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """Bluetooth has a screen of its own, and the other one leaves it alone."""
    config_entry = entry()
    await setup_entry(hass, config_entry)

    async def _open(step: str) -> Any:
        menu = await hass.config_entries.options.async_init(config_entry.entry_id)
        assert "bluetooth" in menu["menu_options"]
        return await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": step}
        )

    form = await _open("bluetooth")
    [kinds] = [k for k in form["data_schema"].schema if k == CONF_BLUETOOTH_KINDS]
    options = form["data_schema"].schema[kinds].config["options"]
    assert options == [{"value": "Tag|||", "label": "Tag"}]
    result = await hass.config_entries.options.async_configure(
        form["flow_id"],
        {CONF_BLUETOOTH_TRACKING: True, CONF_BLUETOOTH_DEVICES: "nonsense"},
    )
    assert result["errors"] == {CONF_BLUETOOTH_DEVICES: "invalid_devices"}

    # A name saved on the card while the screen is open is kept.
    await hass.services.async_call(
        DOMAIN, "name_device", {"mac": ADDRESS, "name": "My Pi"}, blocking=True
    )
    result = await hass.config_entries.options.async_configure(
        form["flow_id"],
        {CONF_BLUETOOTH_TRACKING: True, CONF_BLUETOOTH_KINDS: ["Tag|||"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "My Pi" in config_entry.options[CONF_BLUETOOTH_DEVICES]
    assert hass.states.get("sensor.network_scanner_tag_nearby").state == "2"

    form = await _open("settings")
    await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_DEVICES: ""}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_BLUETOOTH_TRACKING] is True
    assert config_entry.options[CONF_BLUETOOTH_KINDS] == ["Tag|||"]
    assert config_entry.options[CONF_DEVICES] == ""


async def test_no_screen_without_bluetooth(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """There is nothing to turn on."""
    await setup_entry(hass, config_entry)
    menu = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert "bluetooth" not in menu["menu_options"]


async def test_removed_entry(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
    hass_storage: dict[str, Any],
) -> None:
    """Deleting the entry deletes what it heard."""
    config_entry = entry()
    await setup_entry(hass, config_entry)
    config_entry.runtime_data.bluetooth._seeded = True
    await hass.config_entries.async_reload(config_entry.entry_id)
    key = f"{DOMAIN}.{config_entry.entry_id}.bluetooth"
    assert key in hass_storage
    await hass.config_entries.async_remove(config_entry.entry_id)
    assert key not in hass_storage


async def test_diagnostics(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., MockConfigEntry],
    nearby: Any,
) -> None:
    """They say how much there is, and not whose."""
    config_entry = entry(
        **{
            CONF_BLUETOOTH_DEVICES: f"{ADDRESS};My Pi;",
            CONF_BLUETOOTH_KINDS: ["Tag|||"],
        }
    )
    await setup_entry(hass, config_entry)
    result = await async_get_config_entry_diagnostics(hass, config_entry)
    assert result["bluetooth"] == {
        "listening": True,
        "devices": 1,
        "active": 1,
        "kinds": 1,
        "activity": 0,
    }
    assert ADDRESS not in str(result)
    assert "Tag" not in str(result)
