"""Fixtures for Network Scanner tests."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass, field
from pathlib import Path
import threading
from typing import Any
from unittest.mock import patch

import habluetooth.util
import nmap
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.network_scanner.const import (
    CONF_DEVICES,
    CONF_EXTRA_ARGUMENTS,
    CONF_IP_RANGE,
    CONF_NOTIFY_DEVICES,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)
from custom_components.network_scanner.mdns import Service

# habluetooth 10 swapped recover_adapter for recover_adapter_with_result, but
# the Bluetooth mock in pytest-homeassistant-custom-component 0.13.375 still
# patches the old name, so every test errored. Give it the old name to patch,
# and mock the new one below. Remove both once a newer test package includes
# Home Assistant's fix (home-assistant/core#199287).
if not hasattr(habluetooth.util, "recover_adapter"):
    habluetooth.util.recover_adapter = habluetooth.util.recover_adapter_with_result


@pytest.fixture(autouse=True, scope="session")
def mock_bluetooth_recovery() -> Generator[None]:
    """Stop real Bluetooth adapter resets on habluetooth 10, as on 9."""
    with patch("habluetooth.util.recover_adapter_with_result", create=True):
        yield


IP_RANGE = "192.168.1.0/24"


def host(
    ip: str,
    mac: str | None = None,
    vendor: str | None = None,
    hostname: str = "",
) -> dict[str, Any]:
    """Return one host the way python-nmap reports it."""
    addresses = {"ipv4": ip}
    if mac:
        addresses["mac"] = mac
    return {
        "addresses": addresses,
        "vendor": {mac: vendor} if mac and vendor else {},
        "hostnames": [{"name": hostname, "type": "PTR"}] if hostname else [],
        "status": {"state": "up", "reason": "arp-response"},
    }


DEFAULT_HOSTS = {
    "192.168.1.1": host("192.168.1.1", "AA:BB:CC:00:00:01", "Router Co", "router.lan"),
    "192.168.1.10": host("192.168.1.10", "BC:14:14:F1:81:1B", "Brother"),
    "192.168.1.9": host("192.168.1.9", "AA:BB:CC:00:00:09"),
    # Home Assistant's own machine: nmap never reports its MAC.
    "192.168.1.2": host("192.168.1.2"),
}


@dataclass
class FakeNmap:
    """Controls the fake nmap used by the tests."""

    hosts: dict[str, dict[str, Any]] = field(
        default_factory=lambda: dict(DEFAULT_HOSTS)
    )
    installed: bool = True
    scan_error: Exception | None = None
    # When set, scans wait for this event, to simulate a slow network.
    release: threading.Event | None = None
    scans: list[tuple[str, str, int]] = field(default_factory=list)
    # nmap's XML output for the next scans; response times are read from it.
    xml: bytes = b""


@pytest.fixture(autouse=True)
def bluetooth_log_folder(tmp_path: Path) -> Generator[None]:
    """Keep the Bluetooth logs out of the test package's configuration folder."""
    with patch(
        "custom_components.network_scanner.bluetooth_log.STORAGE_DIR",
        str(tmp_path / "bluetooth_log"),
    ):
        yield


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the integration from custom_components."""


@pytest.fixture(autouse=True)
def mock_suggested_range() -> Generator[None]:
    """Don't read the test machine's network adapters."""
    with patch(
        "custom_components.network_scanner.config_flow._async_suggest_ip_range",
        return_value=IP_RANGE,
    ):
        yield


@pytest.fixture(autouse=True)
def own_addresses() -> Generator[dict[str, str]]:
    """Home Assistant's own IP addresses and their MACs: none unless a test adds some."""
    addresses: dict[str, str] = {}

    async def _own_addresses(hass: Any) -> dict[str, str]:
        return dict(addresses)

    with patch(
        "custom_components.network_scanner.coordinator.async_own_addresses",
        _own_addresses,
    ):
        yield addresses


@pytest.fixture(autouse=True)
def announced(mock_async_zeroconf: Any) -> Generator[list[Service]]:
    """The services the network announces: none unless a test adds some."""
    services: list[Service] = []

    async def _find_services(hass: Any) -> list[Service]:
        return list(services)

    with patch(
        "custom_components.network_scanner.coordinator.async_find_services",
        _find_services,
    ):
        yield services


@pytest.fixture
def fake_nmap() -> Generator[FakeNmap]:
    """Replace python-nmap's PortScanner with a controllable fake."""
    state = FakeNmap()

    class FakePortScanner:
        def __init__(self) -> None:
            if not state.installed:
                raise nmap.PortScannerError("nmap program was not found in path")
            self._hosts: dict[str, dict[str, Any]] = {}

        def nmap_version(self) -> tuple[int, int]:
            return (7, 94)

        def scan(self, hosts: str, arguments: str, timeout: int) -> None:
            if state.release is not None:
                state.release.wait(timeout=10)
            state.scans.append((hosts, arguments, timeout))
            if state.scan_error is not None:
                raise state.scan_error
            self._hosts = dict(state.hosts)

        def get_nmap_last_output(self) -> bytes:
            return state.xml

        def all_hosts(self) -> list[str]:
            return list(self._hosts)

        def __getitem__(self, address: str) -> nmap.PortScannerHostDict:
            return nmap.PortScannerHostDict(self._hosts[address])

    with patch(
        "custom_components.network_scanner.scanner.nmap.PortScanner", FakePortScanner
    ):
        yield state


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a version 2 config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
        title=IP_RANGE,
        unique_id=IP_RANGE,
        data={CONF_IP_RANGE: IP_RANGE},
        options={
            CONF_DEVICES: "bc:14:14:f1:81:1b;Brother Printer;Printer",
            CONF_SCAN_INTERVAL: 900,
            CONF_EXTRA_ARGUMENTS: "",
        },
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add and set up an entry, waiting for the background first scan."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


def nmap_xml(times: dict[str, str]) -> bytes:
    """Return nmap XML output giving each IP address this srtt (microseconds)."""
    hosts = "".join(
        f'<host><status state="up"/><address addr="{ip}" addrtype="ipv4"/>'
        f'<times srtt="{srtt}" rttvar="5000" to="100000"/></host>'
        for ip, srtt in times.items()
    )
    return f"<nmaprun>{hosts}</nmaprun>".encode()


NEW_MAC = "24:0A:C4:12:34:56"
DEVICES_SENSOR = "sensor.network_scanner_devices"


def add_new_host(fake_nmap: FakeNmap) -> None:
    """Make the next scan find a device that wasn't on the network before."""
    fake_nmap.hosts["192.168.1.47"] = host("192.168.1.47", NEW_MAC, "Espressif Inc.")


async def rescan(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Run a scan now and wait for everything it triggers."""
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def make_phone(
    hass: HomeAssistant, name: str, raise_exception: Exception | None = None
) -> tuple[str, list[ServiceCall]]:
    """Add a phone with the Home Assistant app; return its device ID and notify calls."""
    app_entry = MockConfigEntry(domain="mobile_app", data={"device_name": name})
    app_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=app_entry.entry_id, identifiers={("mobile_app", name)}
    )
    service = "mobile_app_" + name.lower().replace(" ", "_")
    calls = async_mock_service(hass, "notify", service, raise_exception=raise_exception)
    return device.id, calls


@pytest.fixture
async def phone(hass: HomeAssistant) -> tuple[str, list[ServiceCall]]:
    """A phone named Pixel 8, notified through notify.mobile_app_pixel_8."""
    return make_phone(hass, "Pixel 8")


def entry_with_phones(entry: MockConfigEntry, phone_ids: list[str]) -> MockConfigEntry:
    """Return a copy of an entry that sends alerts to these phones."""
    return MockConfigEntry(
        domain=entry.domain,
        version=entry.version,
        title=entry.title,
        unique_id=entry.unique_id,
        data=dict(entry.data),
        options={**entry.options, CONF_NOTIFY_DEVICES: phone_ids},
    )


@pytest.fixture
async def integration(hass: HomeAssistant) -> None:
    """Load the integration without a network, and its texts with it."""
    assert await async_setup_component(hass, DOMAIN, {})
