"""Names for the Bluetooth card."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
import json
from pathlib import Path
import sys
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockUser
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from homeassistant.core import HomeAssistant

from custom_components.network_scanner import bluetooth, macwho

ADDRESS = "B8:27:EB:44:55:66"
RANDOM = "DA:A1:19:0A:0B:0C"
AIRTAG = "packet:07FF4C0012021003"
MESSAGE = {
    "id": "0x004C",
    "registry": "Bluetooth",
    "name": "Apple, Inc.",
    "type": "AirTag",
    "message": "Find My",
    "status": "Owner nearby",
    "confidence": "confirmed",
}
ANSWERS = {
    ADDRESS: {"vendor": "Raspberry Pi Foundation"},
    RANDOM: {"vendor": ""},
    AIRTAG: {
        "vendor": "Apple, Inc.",
        "messages": [{**MESSAGE, "data": "12021003", "source": "https://x"}],
    },
}


@pytest.fixture
def program(hass: HomeAssistant, tmp_path: Path, integration: None) -> Any:
    """Return a function that installs a stand-in macwho, and the log of its runs."""
    log = tmp_path / "runs"
    log.touch()

    def install(version: str = "v0.6.0", extra: str = "") -> Path:
        path = tmp_path / "macwho"
        path.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            f"if sys.argv[1:] == ['version']: print({version!r}); sys.exit()\n"
            "assert sys.argv[1:] == ['--json', '--quiet']\n"
            f"answers = {ANSWERS!r}\n"
            "inputs = sys.stdin.read().split('\\n')[:-1]\n"
            f"open({str(log)!r}, 'a').write(json.dumps(inputs) + '\\n')\n"
            f"{extra}\n"
            "for i in inputs: print(json.dumps({'input': i, **answers[i]}))\n"
            "sys.exit(1)\n"
        )
        path.chmod(0o755)
        macwho._versions.clear()
        return log

    hass.config.config_dir = str(tmp_path)
    with patch("shutil.which", return_value=None):
        yield install


Ask = Callable[..., Coroutine[Any, Any, dict[str, Any]]]


@pytest.fixture
async def ask(
    hass: HomeAssistant, integration: None, hass_ws_client: WebSocketGenerator
) -> Ask:
    """Ask for names the way the card does."""
    client = await hass_ws_client(hass)

    async def _ask(*inputs: Any) -> dict[str, Any]:
        await client.send_json_auto_id(
            {"type": "network_scanner/bluetooth/names", "inputs": list(inputs)}
        )
        return await client.receive_json()

    return _ask


async def test_names(ask: Ask, program: Any) -> None:
    """macwho names everything in one run, and only once."""
    log = program()
    expected = {
        "macwho": "ok",
        "answers": {
            ADDRESS: {"vendor": "Raspberry Pi Foundation"},
            RANDOM: {},
            AIRTAG: {"messages": [MESSAGE]},
        },
    }
    for _ in range(2):
        assert (await ask(ADDRESS, RANDOM, AIRTAG))["result"] == expected
    assert log.read_text().splitlines() == [json.dumps([ADDRESS, RANDOM, AIRTAG])]


async def test_answers_are_refreshed(ask: Ask, program: Any) -> None:
    """macwho's lists change, so old answers aren't kept for long."""
    log = program()
    await ask(ADDRESS)
    with patch.object(bluetooth, "CACHE_SECONDS", -1):
        await ask(ADDRESS)
    assert len(log.read_text().splitlines()) == 2


async def test_not_installed(ask: Ask, program: Any) -> None:
    """Without macwho the card is told so. Installing it needs no restart."""
    assert (await ask(ADDRESS))["result"] == {"macwho": "missing", "answers": {}}
    program()
    assert (await ask(ADDRESS))["result"]["macwho"] == "ok"


@pytest.mark.parametrize(
    ("version", "status"),
    [("v0.5.0", "old"), ("v0.10.0", "ok"), ("v1.0.0", "ok"), ("dev", "ok")],
)
async def test_version(ask: Ask, program: Any, version: str, status: str) -> None:
    """An older macwho doesn't know Bluetooth broadcasts."""
    program(version)
    assert (await ask(ADDRESS))["result"]["macwho"] == status


@pytest.mark.parametrize(
    "extra", ["sys.exit(3)", "print('junk'); sys.exit(0)", "print('[]'); sys.exit(0)"]
)
async def test_failure(ask: Ask, program: Any, extra: str) -> None:
    """A broken macwho isn't run again right away."""
    log = program(extra=extra)
    for _ in range(2):
        assert (await ask(ADDRESS))["result"] == {"macwho": "failed", "answers": {}}
    assert len(log.read_text().splitlines()) == 1
    program()
    with patch.object(bluetooth, "RETRY_SECONDS", -1):
        assert (await ask(ADDRESS))["result"]["macwho"] == "ok"


async def test_program_that_does_not_run(
    ask: Ask, program: Any, tmp_path: Path
) -> None:
    """For example, one for another processor."""
    program()
    (tmp_path / "macwho").write_bytes(b"\x7fELF junk")
    assert (await ask(ADDRESS))["result"] == {"macwho": "failed", "answers": {}}


@pytest.mark.parametrize(
    "value",
    [
        "",
        "--help",
        "packet:",
        "packet:0",
        "packet:zz",
        f"{ADDRESS}\n",
        ADDRESS.lower(),
        5,
    ],
)
async def test_bad_input(ask: Ask, program: Any, value: Any) -> None:
    """Nothing but addresses and packets reaches macwho."""
    log = program()
    answer = await ask(value)
    assert not answer["success"]
    assert answer["error"]["code"] == "invalid_format"
    assert log.read_text() == ""


async def test_administrators_only(
    ask: Ask, program: Any, hass_admin_user: MockUser
) -> None:
    """Like Home Assistant's own Bluetooth data."""
    hass_admin_user.groups = []
    assert (await ask(ADDRESS))["error"]["code"] == "unauthorized"
