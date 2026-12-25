"""Vendor names from the optional macwho program."""

from __future__ import annotations

from pathlib import Path
import sys
from unittest.mock import patch

import pytest

from custom_components.network_scanner import macwho
from custom_components.network_scanner.scanner import NmapScanner

from .conftest import IP_RANGE, FakeNmap

ROUTER = "AA:BB:CC:00:00:01"
BROTHER = "BC:14:14:F1:81:1B"
NAMELESS = "AA:BB:CC:00:00:09"


def fake_macwho(folder: Path, names: dict[str, str], extra: str = "") -> str:
    """Write a stand-in macwho that answers from ``names``."""
    path = folder / "macwho"
    path.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"names = {names!r}\n"
        "assert sys.argv[1:3] == ['--json', '--quiet']\n"
        f"{extra}\n"
        "for mac in sys.argv[3:]:\n"
        "    print(json.dumps({'input': mac, 'vendor': names.get(mac, '')}))\n"
        "sys.exit(0 if all(mac in names for mac in sys.argv[3:]) else 1)\n"
    )
    path.chmod(0o755)
    return str(path)


def scanned_vendors(config_dir: Path) -> dict[str, str | None]:
    """Scan with the fake nmap and return each MAC address's vendor."""
    with patch("shutil.which", return_value=None):
        hosts = NmapScanner(IP_RANGE, [], str(config_dir)).scan()
    return {host.mac: host.vendor for host in hosts if host.mac}


def test_not_installed_keeps_nmap_names(tmp_path: Path, fake_nmap: FakeNmap) -> None:
    """Without macwho nothing changes."""
    assert scanned_vendors(tmp_path) == {
        ROUTER: "Router Co",
        BROTHER: "Brother",
        NAMELESS: None,
    }


def test_macwho_first_then_nmap(tmp_path: Path, fake_nmap: FakeNmap) -> None:
    """macwho's name wins; nmap's stays where macwho has none."""
    fake_macwho(tmp_path, {BROTHER: "Brother Industries", NAMELESS: "New Co"})
    assert scanned_vendors(tmp_path) == {
        ROUTER: "Router Co",
        BROTHER: "Brother Industries",
        NAMELESS: "New Co",
    }


def test_private_registration_keeps_nmap_name(
    tmp_path: Path, fake_nmap: FakeNmap
) -> None:
    """A hidden IEEE registration says nothing, so nmap's name is better."""
    fake_macwho(tmp_path, {ROUTER: "Private"})
    assert scanned_vendors(tmp_path)[ROUTER] == "Router Co"


@pytest.mark.parametrize(
    "extra",
    ["sys.exit(3)", "sys.exit(2)", "print('not json'); sys.exit(0)"],
    ids=["no list", "too old for --quiet", "bad output"],
)
def test_failure_keeps_nmap_names(
    tmp_path: Path, fake_nmap: FakeNmap, extra: str
) -> None:
    """A broken macwho never breaks a scan."""
    fake_macwho(tmp_path, {BROTHER: "Brother Industries"}, extra)
    assert scanned_vendors(tmp_path)[BROTHER] == "Brother"


def test_slow_macwho_is_stopped(tmp_path: Path, fake_nmap: FakeNmap) -> None:
    """A scan doesn't wait forever for macwho."""
    fake_macwho(tmp_path, {BROTHER: "Late"}, "import time; time.sleep(30)")
    with patch.object(macwho, "TIMEOUT", 0.2):
        assert scanned_vendors(tmp_path)[BROTHER] == "Brother"


def test_find_prefers_the_path(tmp_path: Path) -> None:
    """A macwho on PATH is used before one in the configuration folder."""
    local = fake_macwho(tmp_path, {})
    with patch("shutil.which", return_value="/usr/bin/macwho"):
        assert macwho.find(str(tmp_path)) == "/usr/bin/macwho"
    with patch("shutil.which", return_value=None):
        assert macwho.find(str(tmp_path)) == local
        Path(local).chmod(0o644)
        assert macwho.find(str(tmp_path)) is None
