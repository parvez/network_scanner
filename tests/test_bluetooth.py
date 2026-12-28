"""What the Bluetooth card gets: the devices nearby, and what they are."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
import json
from pathlib import Path
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockUser
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from homeassistant.core import HomeAssistant

from custom_components.network_scanner import bluetooth, macwho

from .bluetooth_data import (
    ADDRESS,
    AIRTAG,
    AIRTAG_DATA,
    AIRTAG_KEY,
    AIRTAG_PACKET,
    HEART_RATE,
    OTHER_DATA,
    ask_nearby,
    heard,
    info,
    write_macwho,
)

RANDOM = "DA:A1:19:0A:0B:0C"
PRIVATE = "12345678-1234-5678-1234-567812345678"

Ask = Callable[..., Coroutine[Any, Any, dict[str, Any]]]


@pytest.fixture
def program(hass: HomeAssistant, tmp_path: Path) -> Any:
    """Return a function that installs a stand-in macwho, and the log of its runs."""

    def install(version: str = "v0.6.0", extra: str = "") -> Path:
        macwho._versions.clear()
        return write_macwho(tmp_path, version, extra)

    hass.config.config_dir = str(tmp_path)
    with (
        patch("shutil.which", return_value=None),
        patch.object(bluetooth, "REUSE_SECONDS", -1),
    ):
        yield install


@pytest.fixture
async def ask(
    hass: HomeAssistant, integration: None, hass_ws_client: WebSocketGenerator
) -> Ask:
    """Ask what is nearby, while Home Assistant hears these devices."""

    async def _ask(*infos: Any) -> dict[str, Any]:
        with heard(hass, list(infos)):
            return await ask_nearby(hass, hass_ws_client)

    return _ask


async def test_nearby(ask: Ask, program: Any) -> None:
    """Every device comes with everything that is known about it."""
    program()
    before = time.time()
    result = (
        await ask(
            info(
                RANDOM,
                manufacturer_data=AIRTAG_DATA,
                service_data={HEART_RATE: b"\x01"},
                time=time.monotonic() - 30,
                raw=b"\x02\x01\x06",
                service_uuids=[HEART_RATE, PRIVATE],
                tx_power=-7,
            )
        )
    )["result"]
    assert result["macwho"] == "ok"
    assert before <= result["now"] <= time.time()
    [device] = result["devices"]
    assert result["now"] - device.pop("heard") == pytest.approx(30, abs=10)
    # The stand-in doesn't know this packet: see the next tests for its words.
    assert device == {
        "address": RANDOM,
        "name": "",
        "address_type": "random",
        "public": False,
        "signal": -60,
        "power": -7,
        "source": "hci0",
        "vendor": "",
        "messages": [],
        "types": [],
        "likely": False,
        "statuses": [],
        "companies": [],
        "numbers": ["0x004C"],
        "services": [],
        "group": "||0x004C|",
        "manufacturer_data": {"0x004C": "12021003"},
        "service_data": {"180D": "01"},
        "private_services": [PRIVATE],
        "raw": "020106",
        # A part without a name has its number.
        "packet": [
            {"name": "Flags", "value": "Discoverable"},
            {"name": "0x99", "value": "00"},
        ],
    }


async def test_macwho_words(ask: Ask, program: Any) -> None:
    """macwho says what the devices are, in one run, and only once."""
    log = program()
    for _ in range(2):
        answer = await ask(
            info(RANDOM, manufacturer_data=AIRTAG_DATA), info(ADDRESS, name="Pi")
        )
        tag, pi = answer["result"]["devices"]
        assert tag["messages"] == [AIRTAG]
        assert tag["types"] == ["AirTag"]
        assert tag["statuses"] == ["Owner nearby"]
        assert tag["companies"] == ["Apple, Inc."]
        assert tag["group"] == AIRTAG_KEY
        assert pi["vendor"] == "Raspberry Pi Foundation"
        assert pi["companies"] == ["Raspberry Pi Foundation"]
        assert pi["group"] == "Pi||Raspberry Pi Foundation|"
    assert log.read_text().splitlines() == [
        json.dumps([RANDOM, AIRTAG_PACKET, ADDRESS])
    ]


async def test_older_macwho(ask: Ask, program: Any) -> None:
    """Before 0.7.0 macwho gives no values, and the rest still works."""
    program()
    [device] = (await ask(info(RANDOM, manufacturer_data=OTHER_DATA)))["result"][
        "devices"
    ]
    assert device["companies"] == ["Apple, Inc."]
    assert device["messages"][0]["values"] == []
    assert device["packet"] == []


async def test_cards_share_an_answer(ask: Ask, program: Any) -> None:
    """Several cards on a page don't each start the work again."""
    program()
    with patch.object(bluetooth, "REUSE_SECONDS", 60):
        first = await ask(info(ADDRESS))
        assert (await ask())["result"] == first["result"]


async def test_remembers_the_last_known_message(ask: Ask, program: Any) -> None:
    """A device that also sends messages macwho doesn't know keeps its type."""
    program()
    await ask(info(RANDOM, manufacturer_data=AIRTAG_DATA))
    unknown = info(RANDOM, manufacturer_data=OTHER_DATA)
    [device] = (await ask(unknown))["result"]["devices"]
    assert device["types"] == ["AirTag"]
    with patch.object(bluetooth, "REMEMBER_SECONDS", -1):
        [device] = (await ask(unknown))["result"]["devices"]
    assert device["types"] == []
    assert device["companies"] == ["Apple, Inc."]


def test_packet() -> None:
    """What a device sends, as macwho reads it: length, type and data."""
    assert bluetooth.packet({}, {}, []) is None
    # A service of a maker's own has no number that macwho knows.
    private = PRIVATE
    assert bluetooth.packet({}, {private: b"\x01"}, [private]) is None
    assert bluetooth.packet(
        {0x4C: b"\x12\x02"}, {HEART_RATE: b"\x01"}, [HEART_RATE]
    ) == ("packet:05FF4C00120204160D180103030D18")
    long = bluetooth.packet({1: bytes(300)}, {}, [])
    assert long is not None
    assert long.startswith("packet:FFFF0100")
    assert len(long) == len("packet:") + 2 * 256


def test_describe() -> None:
    """Companies in messages come before the one of the address."""
    service = {**AIRTAG, "registry": "Service", "name": "Heart Rate", "type": ""}
    assert bluetooth.describe([AIRTAG], "Someone else", "")["group"] == AIRTAG_KEY
    assert bluetooth.describe([service], "Maker", "")["group"] == "||Maker|Heart Rate"
    reported = {**AIRTAG, "confidence": "reported"}
    assert bluetooth.describe([reported], "", "")["likely"]
    assert not bluetooth.describe([reported, AIRTAG], "", "")["likely"]
    assert bluetooth.describe([], "", "a|b")["group"] == "a b|||"


def test_describe_by_number() -> None:
    """Without a name from macwho, the company's number tells kinds apart."""
    unnamed = bluetooth.describe([], "", "", [0x75, 0x4C])
    assert unnamed["numbers"] == ["0x004C", "0x0075"]
    assert unnamed["companies"] == []
    assert unnamed["group"] == "||0x004C, 0x0075|"
    for known in (
        bluetooth.describe([AIRTAG], "", "", [0x4C]),
        bluetooth.describe([], "Maker", "", [0x4C]),
    ):
        assert known["numbers"] == []
        assert "0x" not in known["group"]


@pytest.mark.parametrize(
    ("details", "kind"),
    [
        ({"props": {"AddressType": "public"}}, "public"),
        ({"props": {"AddressType": "random"}}, "random"),
        # An adapter's own numbers mean something else than a proxy's.
        ({"props": {"AddressType": "random"}, "address_type": 0}, "random"),
        ({"props": {}, "address_type": 1}, None),
        # A proxy: 0 is public, 1 is random.
        ({"address_type": 0}, "public"),
        ({"address_type": 1}, "random"),
        ({}, None),
        (None, None),
    ],
)
def test_address_type(details: Any, kind: str | None) -> None:
    """Only what Home Assistant says about an address, and no guesses."""
    assert bluetooth.address_type(details) == kind


async def test_address_type_is_remembered(ask: Ask, program: Any) -> None:
    """A later message that doesn't say it doesn't change it."""
    program()
    silent = info(ADDRESS, details={"props": {"Adapter": "/org/bluez/hci0"}})
    [device] = (await ask(silent))["result"]["devices"]
    assert device["address_type"] is None
    assert not device["public"]
    for message in (info(ADDRESS, public=True), silent):
        [device] = (await ask(message))["result"]["devices"]
        assert device["address_type"] == "public"
        assert device["public"]


async def test_address_type_from_the_adapter(
    hass: HomeAssistant,
    integration: None,
    hass_ws_client: WebSocketGenerator,
    program: Any,
) -> None:
    """If the newest message doesn't say it, the adapter's own list can."""
    program()
    silent = info(ADDRESS, details={"props": {}})
    adapter = SimpleNamespace(ble_device=info(ADDRESS, public=True).device)
    with (
        heard(hass, [silent]),
        patch(
            "homeassistant.components.bluetooth.async_scanner_devices_by_address",
            return_value=[adapter],
        ),
    ):
        [device] = (await ask_nearby(hass, hass_ws_client))["result"]["devices"]
    assert device["public"]


async def test_address_types_have_a_limit(ask: Ask, program: Any) -> None:
    """Random addresses that are gone are forgotten, and public ones kept."""
    program()
    await ask(info(ADDRESS, public=True), info(RANDOM))
    with patch.object(bluetooth, "CACHE_SIZE", 1):
        await ask()
    silent = {"props": {}}
    pi, random = (
        await ask(info(ADDRESS, details=silent), info(RANDOM, details=silent))
    )["result"]["devices"]
    assert pi["address_type"] == "public"
    assert random["address_type"] is None


async def test_unknown_power(ask: Ask, program: Any) -> None:
    """Bluetooth has a number for a power that isn't known."""
    program()
    [device] = (await ask(info(RANDOM, tx_power=-127)))["result"]["devices"]
    assert device["power"] is None


async def test_real_bluetooth(
    hass: HomeAssistant,
    enable_bluetooth: None,
    program: Any,
    integration: None,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Home Assistant's own Bluetooth, with one message."""
    from homeassistant.components.bluetooth import async_get_advertisement_callback

    program()
    async_get_advertisement_callback(hass)(
        info(ADDRESS, public=True, manufacturer_data=AIRTAG_DATA)
    )
    [device] = (await ask_nearby(hass, hass_ws_client))["result"]["devices"]
    assert device["address"] == ADDRESS
    assert device["public"]
    assert device["types"] == ["AirTag"]


async def test_no_bluetooth(
    hass: HomeAssistant,
    program: Any,
    integration: None,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Without Bluetooth nothing is nearby."""
    program()
    assert (await ask_nearby(hass, hass_ws_client))["result"]["devices"] == []
    assert not bluetooth.is_listening(hass)


async def test_answers_are_refreshed(ask: Ask, program: Any) -> None:
    """macwho's lists change, so old answers aren't kept for long."""
    log = program()
    await ask(info(ADDRESS))
    with patch.object(bluetooth, "CACHE_SECONDS", -1):
        await ask(info(ADDRESS))
    assert len(log.read_text().splitlines()) == 2


async def test_not_installed(ask: Ask, program: Any) -> None:
    """Without macwho the card is told so. Installing it needs no restart."""
    result = (await ask(info(ADDRESS)))["result"]
    assert result["macwho"] == "missing"
    assert result["devices"][0]["address"] == ADDRESS
    program()
    assert (await ask(info(ADDRESS)))["result"]["macwho"] == "ok"


@pytest.mark.parametrize(
    ("version", "status"),
    [("v0.5.0", "old"), ("v0.10.0", "ok"), ("v1.0.0", "ok"), ("dev", "ok")],
)
async def test_version(ask: Ask, program: Any, version: str, status: str) -> None:
    """An older macwho doesn't know Bluetooth broadcasts."""
    program(version)
    assert (await ask(info(ADDRESS)))["result"]["macwho"] == status


@pytest.mark.parametrize(
    "extra", ["sys.exit(3)", "print('junk'); sys.exit(0)", "print('[]'); sys.exit(0)"]
)
async def test_failure(ask: Ask, program: Any, extra: str) -> None:
    """A broken macwho isn't run again right away."""
    log = program(extra=extra)
    for _ in range(2):
        assert (await ask(info(ADDRESS)))["result"]["macwho"] == "failed"
    assert len(log.read_text().splitlines()) == 1
    program()
    with patch.object(bluetooth, "RETRY_SECONDS", -1):
        assert (await ask(info(ADDRESS)))["result"]["macwho"] == "ok"


async def test_program_that_does_not_run(
    ask: Ask, program: Any, tmp_path: Path
) -> None:
    """For example, one for another processor."""
    program()
    (tmp_path / "macwho").write_bytes(b"\x7fELF junk")
    assert (await ask(info(ADDRESS)))["result"]["macwho"] == "failed"


async def test_administrators_only(
    ask: Ask, program: Any, hass_admin_user: MockUser
) -> None:
    """Like Home Assistant's own Bluetooth data."""
    hass_admin_user.groups = []
    assert (await ask(info(ADDRESS)))["error"]["code"] == "unauthorized"
