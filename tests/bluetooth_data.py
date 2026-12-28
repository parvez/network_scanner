"""Made-up Bluetooth devices, and a stand-in for macwho."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
import sys
import time
from typing import Any
from unittest.mock import patch

from bleak.backends.device import BLEDevice
from habluetooth import BluetoothServiceInfoBleak
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from homeassistant.core import HomeAssistant

ADDRESS = "B8:27:EB:44:55:66"
APPLE = {
    "id": "0x004C",
    "registry": "Bluetooth",
    "name": "Apple, Inc.",
    "type": "",
    "message": "",
    "status": "",
    "confidence": "",
}
AIRTAG = {
    **APPLE,
    "type": "AirTag",
    "message": "Find My",
    "status": "Owner nearby",
    "confidence": "confirmed",
    "values": [{"name": "Battery", "value": "Medium"}],
}
AIRTAG_DATA = {0x4C: bytes.fromhex("12021003")}
AIRTAG_KEY = "|AirTag|Apple, Inc.|"
AIRTAG_PACKET = "packet:07FF4C0012021003"
OTHER_DATA = {0x4C: bytes.fromhex("99")}
HEART_RATE = "0000180d-0000-1000-8000-00805f9b34fb"
ANSWERS: dict[str, dict[str, Any]] = {
    ADDRESS: {"vendor": "Raspberry Pi Foundation"},
    AIRTAG_PACKET: {"messages": [AIRTAG]},
    "packet:020106": {
        "messages": [],
        "packet": [
            {"type": "0x01", "name": "Flags", "value": "Discoverable"},
            {"type": "0x99", "name": "", "value": "00"},
        ],
    },
    "packet:04FF4C0099": {"messages": [APPLE]},
    "packet:03030D18": {
        "messages": [
            {**APPLE, "id": "0x180D", "registry": "Service", "name": "Heart Rate"}
        ]
    },
}


def info(address: str, **changes: Any) -> BluetoothServiceInfoBleak:
    """Return what Home Assistant has heard from a device, a random one by default."""
    public = changes.pop("public", False)
    details = changes.pop(
        "details", {"props": {"AddressType": "public" if public else "random"}}
    )
    name = changes.pop("name", address)
    values: dict[str, Any] = {
        "rssi": -60,
        "manufacturer_data": {},
        "service_data": {},
        "service_uuids": [],
        "source": "hci0",
        "advertisement": None,
        "connectable": False,
        "time": time.monotonic(),
        "tx_power": None,
        "raw": None,
        **changes,
    }
    return BluetoothServiceInfoBleak(
        name=name, address=address, device=BLEDevice(address, name, details), **values
    )


@contextmanager
def heard(
    hass: HomeAssistant, infos: list[BluetoothServiceInfoBleak], scanners: int = 1
) -> Generator[None]:
    """Make Home Assistant's Bluetooth hear these devices."""
    hass.config.components.add("bluetooth")
    with (
        patch(
            "homeassistant.components.bluetooth.async_discovered_service_info",
            side_effect=lambda hass, connectable: list(infos),
        ),
        patch(
            "homeassistant.components.bluetooth.async_scanner_devices_by_address",
            return_value=[],
        ),
        patch(
            "homeassistant.components.bluetooth.async_scanner_count",
            return_value=scanners,
        ),
    ):
        yield


def write_macwho(folder: Path, version: str = "v0.6.0", extra: str = "") -> Path:
    """Write a macwho that knows ANSWERS; return the log of what it was asked."""
    log = folder / "runs"
    log.touch()
    path = folder / "macwho"
    path.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"if sys.argv[1:] == ['version']: print({version!r}); sys.exit()\n"
        "assert sys.argv[1:] == ['--json', '--quiet']\n"
        f"answers = {ANSWERS!r}\n"
        "inputs = sys.stdin.read().split('\\n')[:-1]\n"
        f"open({str(log)!r}, 'a').write(json.dumps(inputs) + '\\n')\n"
        f"{extra}\n"
        "for i in inputs:\n"
        "  print(json.dumps({'input': i, 'vendor': '', **answers.get(i, {})}))\n"
        "sys.exit(1)\n"
    )
    path.chmod(0o755)
    return log


async def ask_nearby(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> dict[str, Any]:
    """Ask what is nearby the way the card does."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "network_scanner/bluetooth/nearby"})
    return await client.receive_json()
