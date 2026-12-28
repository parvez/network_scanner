"""The log with the details of every Bluetooth address."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockUser,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.network_scanner.bluetooth_log import BluetoothLog, log_path
from custom_components.network_scanner.bluetooth_tracking import GONE_AFTER
from custom_components.network_scanner.const import (
    CONF_BLUETOOTH_DEVICES,
    CONF_BLUETOOTH_IGNORED,
    CONF_BLUETOOTH_LOG,
    CONF_BLUETOOTH_TRACKING,
)
from custom_components.network_scanner.scanner import KnownDevice

from .bluetooth_data import ADDRESS, heard, info
from .conftest import FakeNmap, setup_entry

PHONE = "5A:00:00:00:00:01"


def device(address: str = PHONE, **changes: Any) -> dict[str, Any]:
    """Return a device as the bluetooth module gives it."""
    return {
        "address": address,
        "name": "",
        "address_type": "random",
        "public": False,
        "signal": -70,
        "power": None,
        "source": "hci0",
        "vendor": "",
        "messages": [],
        "types": [],
        "likely": False,
        "statuses": [],
        "companies": [],
        "numbers": [],
        "services": [],
        "group": "|||",
        "manufacturer_data": {},
        "service_data": {},
        "private_services": [],
        "raw": None,
        "packet": [],
        **changes,
    }


class Recorder:
    """Runs a log minute by minute."""

    def __init__(self, hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
        self.hass = hass
        self.freezer = freezer
        self.known: set[str] = set()
        self.start()

    def start(self) -> None:
        """Start as after a restart."""
        self.log = BluetoothLog(self.hass, "entry")
        self.since: Any = None

    async def run(self, minutes: int, *nearby: dict[str, Any]) -> None:
        """Let these devices be heard every minute."""
        for _ in range(minutes):
            self.freezer.tick(60)
            now = dt_util.utcnow()
            self.since = self.since or now
            await self.log.async_record(
                [{"heard": now.timestamp(), **found} for found in nearby],
                now,
                self.since,
                self.known,
                GONE_AFTER,
            )

    async def read(self, limit: int = 200, **changes: Any) -> dict[str, Any]:
        """Return a part of the log."""
        return await self.log.async_read({}, set(), limit, **changes)

    async def events(self) -> list[tuple[str, str]]:
        """Return what happened, oldest first."""
        entries = (await self.read())["entries"]
        return [(e["event"], e["device"]["address"]) for e in reversed(entries)]


@pytest.fixture
async def recorder(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> Recorder:
    """A log after its first minutes."""
    recorder = Recorder(hass, freezer)
    await recorder.log.async_load()
    await recorder.run(11)
    return recorder


async def test_first_devices_were_already_here(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """They are in the log, but not as new."""
    recorder = Recorder(hass, freezer)
    await recorder.log.async_load()
    await recorder.run(12, device())
    await recorder.run(1, device(), device(ADDRESS))
    assert await recorder.events() == [("here", PHONE), ("new", ADDRESS)]


async def test_new_left_and_back(recorder: Recorder) -> None:
    """Every address is in it, with how long it was here and away."""
    await recorder.run(5, device())
    await recorder.run(10)
    await recorder.run(20)
    await recorder.run(1, device())
    assert await recorder.events() == [("new", PHONE), ("left", PHONE), ("back", PHONE)]
    back, left, new = (await recorder.read())["entries"]
    assert (new["away"], new["stayed"]) == (None, None)
    assert (left["away"], left["stayed"]) == (None, 4 * 60)
    assert (back["away"], back["stayed"]) == (31 * 60, None)
    assert left["time"] - left["device"]["heard"] == 600


async def test_known_device_is_not_new(recorder: Recorder) -> None:
    """Tracking can know a device that the log doesn't have any more."""
    recorder.known = {ADDRESS}
    await recorder.run(1, device(ADDRESS))
    assert await recorder.events() == [("back", ADDRESS)]


async def test_details(recorder: Recorder) -> None:
    """An entry has what was known at that moment."""
    message = {"name": "Apple, Inc.", "message": "Find My", "status": "", "values": []}
    first = device(
        name="Dishwasher", types=["Appliance"], likely=True, raw="0201", signal=-60
    )
    await recorder.run(1, first)
    # Not every message says everything, so what an earlier one said is kept.
    await recorder.run(1, device(messages=[message], signal=-80))
    await recorder.run(10)
    left, new = (await recorder.read())["entries"]
    expected = {k: v for k, v in first.items() if k not in ("public", "group")}
    assert new["device"] == {**expected, "heard": new["time"]}
    assert left["device"]["messages"] == [message]
    assert left["device"]["name"] == "Dishwasher"
    assert (left["device"]["types"], left["device"]["likely"]) == (["Appliance"], True)
    assert (left["device"]["raw"], left["device"]["signal"]) == ("0201", -80)


async def test_only_the_newest(recorder: Recorder) -> None:
    """There is a limit to how many are kept, not to how old they are."""
    with patch("custom_components.network_scanner.bluetooth_log.MAX_LOG", 5):
        await recorder.run(1, *(device(f"5A:00:00:00:00:{n:02X}") for n in range(8)))
    events = await recorder.events()
    assert [address[-2:] for _, address in events] == ["03", "04", "05", "06", "07"]
    recorder.freezer.tick(timedelta(days=400))
    await recorder.run(1)
    assert len(await recorder.events()) == 5 + 8


async def test_pages(recorder: Recorder) -> None:
    """Older entries come after the last one shown."""
    await recorder.run(1, *(device(f"5A:00:00:00:00:{n:02X}") for n in range(5)))
    page = await recorder.read(2)
    assert page["more"]
    page2 = await recorder.read(3, before=page["entries"][-1]["id"])
    assert not page2["more"]
    found = [e["device"]["address"][-1] for e in page["entries"] + page2["entries"]]
    assert found == ["4", "3", "2", "1", "0"]


async def test_search_names_and_ignored(recorder: Recorder) -> None:
    """A search also finds the names given to devices."""
    await recorder.run(
        1, device(name="Dishwasher"), device(ADDRESS, companies=["Raspberry Pi"])
    )

    async def _found(search: str, **changes: Any) -> list[str]:
        options = {"known_devices": {}, "ignored": set(), **changes}
        page = await recorder.log.async_read(**options, limit=9, search=search)
        return [entry["device"]["address"] for entry in page["entries"]]

    names = {ADDRESS: KnownDevice("Living room", "Computer")}
    assert await _found("  dishWASHER ") == [PHONE]
    assert await _found("raspberry") == [ADDRESS]
    assert await _found("b8:27") == [ADDRESS]
    # The names of the fields don't count, and neither do SQL's wildcards.
    assert await _found("signal") == await _found("%") == []
    assert await _found("living") == []
    assert await _found("living", known_devices=names) == [ADDRESS]
    assert await _found("", ignored={ADDRESS, PHONE}) == []
    # Names win from the ignored list.
    assert await _found("", ignored={ADDRESS}, known_devices=names) == [ADDRESS, PHONE]


async def test_restart(recorder: Recorder) -> None:
    """Devices that are still here aren't new, and get time to be heard."""
    await recorder.run(1, device(), device(ADDRESS))
    before = await recorder.events()
    await recorder.log.async_stop()
    recorder.start()
    await recorder.log.async_load()
    recorder.freezer.tick(timedelta(hours=8))
    await recorder.run(10, device())
    assert await recorder.events() == before
    await recorder.run(1, device())
    assert await recorder.events() == [*before, ("left", ADDRESS)]
    # It isn't known when it was last heard.
    [left, *_] = (await recorder.read())["entries"]
    assert (left["stayed"], left["device"]["heard"]) == (None, None)


async def test_broken_file(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A log that doesn't work is said once, and stops nothing."""
    path = log_path(hass, "entry")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not a database" * 100)
    recorder = Recorder(hass, freezer)
    await recorder.log.async_load()
    await recorder.run(3, device())
    await recorder.run(12)
    assert caplog.text.count("doesn't work") == 1


# The rest is about what Home Assistant shows of it.


@pytest.fixture
def nearby(hass: HomeAssistant) -> Any:
    """What Home Assistant hears."""
    infos = [
        info(ADDRESS, public=True, name="Pi", raw=bytes.fromhex("020106")),
        info(PHONE, name="Phone"),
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


@pytest.fixture
def entry(config_entry: MockConfigEntry, hass: HomeAssistant) -> Callable[..., Any]:
    """Set up an entry with tracking on."""

    async def _entry(**options: Any) -> MockConfigEntry:
        config_entry.add_to_hass(hass)
        hass.config_entries.async_update_entry(
            config_entry,
            options={
                **config_entry.options,
                CONF_BLUETOOTH_TRACKING: True,
                **options,
            },
        )
        await setup_entry(hass, config_entry)
        return config_entry

    return _entry


async def ask(client: Any, **changes: Any) -> dict[str, Any]:
    """Ask for the log the way the card does."""
    await client.send_json_auto_id({"type": "network_scanner/bluetooth/log", **changes})
    return await client.receive_json()


async def test_on_by_default(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., Any],
    nearby: Any,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Administrators can ask for it, with the current names."""
    await entry(**{CONF_BLUETOOTH_DEVICES: f"{ADDRESS};My Pi;Computer"})
    client = await hass_ws_client(hass)
    result = (await ask(client))["result"]
    assert result["on"]
    assert not result["more"]
    found = {e["device"]["address"]: e for e in result["entries"]}
    assert found.keys() == {ADDRESS, PHONE}
    assert {e["event"] for e in result["entries"]} == {"here"}
    assert (found[ADDRESS]["name"], found[ADDRESS]["type"]) == ("My Pi", "Computer")
    assert found[ADDRESS]["device"]["raw"] == "020106"
    assert found[PHONE]["name"] == "Unknown Device"

    # The sensors, which every user can see, don't have it.
    assert "020106" not in str(hass.states.async_all())
    assert PHONE not in str(hass.states.async_all())

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len((await ask(client))["result"]["entries"]) == 2
    assert (await ask(client, limit=1000))["error"]["code"] == "invalid_format"


async def test_only_for_administrators(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., Any],
    nearby: Any,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """Others can't ask for it."""
    await entry()
    hass_admin_user.groups = []
    answer = await ask(await hass_ws_client(hass))
    assert answer["error"]["code"] == "unauthorized"


async def test_turning_it_off_deletes_it(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., Any],
    nearby: Any,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Tracking goes on without it."""
    config_entry = await entry(**{CONF_BLUETOOTH_IGNORED: PHONE})
    path = log_path(hass, config_entry.entry_id)
    assert path.exists()
    menu = await hass.config_entries.options.async_init(config_entry.entry_id)
    form = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "bluetooth"}
    )
    await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_BLUETOOTH_TRACKING: True, CONF_BLUETOOTH_LOG: False}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_BLUETOOTH_LOG] is False
    assert config_entry.runtime_data.bluetooth is not None
    assert not path.exists()
    result = (await ask(await hass_ws_client(hass)))["result"]
    assert result == {"on": False, "entries": [], "more": False}


async def test_removed_entry(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    entry: Callable[..., Any],
    nearby: Any,
) -> None:
    """Deleting the entry deletes its log."""
    config_entry = await entry()
    path = log_path(hass, config_entry.entry_id)
    assert path.exists()
    await hass.config_entries.async_remove(config_entry.entry_id)
    assert not path.exists()
