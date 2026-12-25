"""Tests for the services devices announce with mDNS."""

from __future__ import annotations

from collections.abc import Callable, Generator
from datetime import timedelta
import socket
import threading
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
import nmap
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from zeroconf import BadTypeInNameException, ServiceStateChange
from zeroconf.asyncio import AsyncServiceInfo

from homeassistant.core import HomeAssistant

from custom_components.network_scanner.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.network_scanner.mdns import (
    Service,
    async_find_services,
    browse,
    decode_details,
    service_label,
)

from .conftest import DEVICES_SENSOR, FakeNmap, host, rescan, setup_entry
from .test_fields import device
from .test_presence import PRINTER, ROUTER

MDNS = "custom_components.network_scanner.mdns"
ZWAVE = "_zwave-js-server._tcp.local."


def printing(*addresses: str, name: str = "Brother HL") -> Service:
    """Return a printer's announcement."""
    return Service(
        type="_ipp._tcp",
        name=name,
        host="brother.local",
        addresses=addresses or ("192.168.1.10",),
        port=631,
        details={"ty": "Brother HL-L2350DW"},
    )


async def test_services_on_device(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    announced: list[Service],
) -> None:
    """Everything announced is listed on the device with that address, only there."""
    announced.append(printing("192.168.1.10", "fe80::1"))
    await setup_entry(hass, config_entry)
    assert device(hass, PRINTER)["services"] == [
        {
            "type": "_ipp._tcp",
            "label": "Printer (IPP)",
            "name": "Brother HL",
            "host": "brother.local",
            "addresses": ["192.168.1.10", "fe80::1"],
            "port": 631,
            "details": {"ty": "Brother HL-L2350DW"},
        }
    ]
    assert device(hass, ROUTER)["services"] == []


async def test_missed_service_is_kept_for_a_while(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    announced: list[Service],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A service one scan doesn't hear stays, as long as a missed device would."""
    announced.append(printing())
    await setup_entry(hass, config_entry)
    announced.clear()
    freezer.tick(timedelta(minutes=15))
    await rescan(hass, config_entry)
    assert len(device(hass, PRINTER)["services"]) == 1
    freezer.tick(timedelta(minutes=16))
    await rescan(hass, config_entry)
    assert device(hass, PRINTER)["services"] == []


async def test_service_moves_with_its_address(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    announced: list[Service],
) -> None:
    """A service announced from another device leaves the first one at once."""
    announced.append(printing())
    await setup_entry(hass, config_entry)
    announced[:] = [printing("192.168.1.1")]
    await rescan(hass, config_entry)
    assert device(hass, PRINTER)["services"] == []
    assert len(device(hass, ROUTER)["services"]) == 1


async def test_services_follow_the_mac(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    announced: list[Service],
) -> None:
    """A device that changes address keeps its services, without duplicates."""
    announced.append(printing())
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.10"]
    fake_nmap.hosts["192.168.1.77"] = host("192.168.1.77", PRINTER, "Brother")
    announced[:] = [printing("192.168.1.77")]
    await rescan(hass, config_entry)
    services = device(hass, PRINTER)["services"]
    assert [service["addresses"] for service in services] == [["192.168.1.77"]]


async def test_forgotten_device_loses_its_services(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    announced: list[Service],
) -> None:
    """Forgetting a device also forgets what it announced."""
    announced.append(printing("192.168.1.1"))
    await setup_entry(hass, config_entry)
    coordinator = config_entry.runtime_data
    await coordinator.async_forget_devices([ROUTER])
    announced.clear()
    await rescan(hass, config_entry)
    assert device(hass, ROUTER)["services"] == []


async def test_failed_scan_stops_listening(
    hass: HomeAssistant, fake_nmap: FakeNmap, config_entry: MockConfigEntry
) -> None:
    """When nmap fails the scan fails right away, without waiting for services."""
    await setup_entry(hass, config_entry)
    fake_nmap.scan_error = nmap.PortScannerError("no")
    never = hass.loop.create_future()
    # nmap fails only once listening has started, so there is something to stop.
    fake_nmap.release = threading.Event()

    async def _listen(hass: Any) -> list[Service]:
        fake_nmap.release.set()
        return await never

    with patch(
        "custom_components.network_scanner.coordinator.async_find_services", _listen
    ):
        await rescan(hass, config_entry)
    assert hass.states.get(DEVICES_SENSOR).state == "unavailable"
    assert never.cancelled()


async def test_diagnostics_hide_service_identity(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    announced: list[Service],
) -> None:
    """Bug reports keep a service's type and port, not what identifies it."""
    announced.append(printing())
    await setup_entry(hass, config_entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    service = next(
        d["services"][0] for d in diagnostics["last_scan"]["devices"] if d["services"]
    )
    assert (service["type"], service["port"]) == ("_ipp._tcp", 631)
    for key in ("name", "host", "addresses", "details"):
        assert service[key] == "**REDACTED**"


def test_labels() -> None:
    """Common types have a readable name; others show their own."""
    assert service_label("_zwave-js-server._tcp") == "Z-Wave JS server"
    assert service_label("_something-new._udp") == "something-new"


def test_decode_details() -> None:
    """Text is kept, binary values become hex, and flags have no value."""
    assert decode_details(
        {b"ty": "Büro".encode(), b"id": b"\xff\x00", b"ctl": b"a\x00", b"flag": None}
    ) == {"ty": "Büro", "id": "ff00", "ctl": "6100", "flag": None}


@pytest.fixture
def network() -> Generator[dict[str, list[AsyncServiceInfo]]]:
    """A pretend network: the services of each type, found at once when browsed."""
    services: dict[str, list[AsyncServiceInfo]] = {}
    browsers: list[MagicMock] = []

    def _browser(zc: Any, service_type: str, handlers: list[Callable]) -> MagicMock:
        if service_type == "bad":
            raise BadTypeInNameException
        names = (
            list(services)
            if service_type.startswith("_services.")
            else [info.name for info in services[service_type]]
        )
        for name in names:
            handlers[0](
                zeroconf=zc,
                service_type=service_type,
                name=name,
                state_change=ServiceStateChange.Added,
            )
        browsers.append(MagicMock(async_cancel=AsyncMock()))
        return browsers[-1]

    def _info(service_type: str, name: str) -> AsyncServiceInfo:
        info = next(i for i in services[service_type] if i.name == name)
        info.async_request = AsyncMock(return_value=info.port != 0)
        return info

    with (
        patch(f"{MDNS}.AsyncServiceBrowser", _browser),
        patch(f"{MDNS}.AsyncServiceInfo", _info),
        patch(f"{MDNS}.LISTEN_TIME", 0),
    ):
        yield services
    for browser in browsers:
        browser.async_cancel.assert_awaited_once()


class Info(AsyncServiceInfo):
    """An AsyncServiceInfo whose lookup can be replaced."""


def zwave(name: str = "4289358504", port: int = 8092) -> Info:
    """Return a Z-Wave JS server's announcement, as zeroconf gives it."""
    return Info(
        ZWAVE,
        f"{name}.{ZWAVE}",
        port=port,
        server=f"{name}.local.",
        addresses=[
            socket.inet_pton(socket.AF_INET6, "fe80::1"),
            socket.inet_aton("10.100.1.15"),
        ],
        properties={"serverVersion": "3.13.0"},
    )


async def test_browse(network: dict[str, list[AsyncServiceInfo]]) -> None:
    """Each type is browsed and each service looked up; malformed ones are skipped."""
    network["bad"] = []
    network[ZWAVE] = [zwave(), zwave("silent", port=0)]
    assert await browse(MagicMock()) == [
        Service(
            type="_zwave-js-server._tcp",
            name="4289358504",
            host="4289358504.local",
            addresses=("10.100.1.15", "fe80::1"),
            port=8092,
            details={"serverVersion": "3.13.0"},
        )
    ]


async def test_one_failed_lookup_keeps_the_rest(
    network: dict[str, list[AsyncServiceInfo]],
) -> None:
    """An announcement that can't be read doesn't hide the others."""
    network[ZWAVE] = [zwave(), zwave("odd")]
    with patch(f"{MDNS}.decode_details", side_effect=[{}, ValueError("odd")]):
        assert [s.name for s in await browse(MagicMock())] == ["4289358504"]


async def test_find_services_survives_errors(hass: HomeAssistant) -> None:
    """If mDNS isn't available there are simply no services."""
    with patch(f"{MDNS}.zeroconf.async_get_async_instance", side_effect=OSError("no")):
        assert await async_find_services(hass) == []


async def test_find_services_uses_home_assistants_zeroconf(
    hass: HomeAssistant, mock_async_zeroconf: MagicMock
) -> None:
    """Home Assistant's own zeroconf instance does the listening."""
    with patch(f"{MDNS}.browse", return_value=[printing()]) as mock_browse:
        assert await async_find_services(hass) == [printing()]
    mock_browse.assert_awaited_once_with(mock_async_zeroconf.zeroconf)
