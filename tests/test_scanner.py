"""Tests for the nmap scanner and input parsing (no Home Assistant needed)."""

from __future__ import annotations

import ipaddress

import pytest

from custom_components.network_scanner.const import SCAN_TIMEOUT
from custom_components.network_scanner.scanner import (
    InvalidArgumentsError,
    InvalidTargetError,
    KnownDevice,
    NmapScanner,
    ScannedHost,
    add_ignored,
    check_nmap_installed,
    merge_ignored,
    normalize_mac,
    parse_device_list,
    parse_extra_arguments,
    parse_ignored_list,
    parse_response_times,
    parse_targets,
    set_device_name,
    target_addresses,
    validate_device_name,
)

from .conftest import FakeNmap, host, nmap_xml


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("bc:14:14:f1:81:1b", "BC:14:14:F1:81:1B"),
        ("BC-14-14-F1-81-1B", "BC:14:14:F1:81:1B"),
        ("bc14.14f1.811b", "BC:14:14:F1:81:1B"),
        ("bc1414f1811b", "BC:14:14:F1:81:1B"),
        (" bc:14:14:f1:81:1b ", "BC:14:14:F1:81:1B"),
        ("bc:14:14:f1:81", None),
        ("bc:14:14:f1:81:1g", None),
        ("", None),
    ],
)
def test_normalize_mac(value: str, expected: str | None) -> None:
    """MACs in common notations normalize; anything else is rejected."""
    assert normalize_mac(value) == expected


def test_parse_device_list() -> None:
    """Valid lines are parsed; comments and blanks skipped; bad lines reported."""
    devices, bad_lines = parse_device_list(
        "\n".join(
            [
                "# printers",
                "bc:14:14:f1:81:1b;Brother Printer;Cloud Network Technology",
                "",
                "AA-BB-CC-00-00-09;Phone",
                "not-a-mac;Thing;Type",
                "aa:bb:cc:00:00:01;;Router",
                "  aa:bb:cc:00:00:02 ; Laptop ; Computer ; extra  ",
            ]
        )
    )
    assert devices == {
        "BC:14:14:F1:81:1B": KnownDevice("Brother Printer", "Cloud Network Technology"),
        "AA:BB:CC:00:00:09": KnownDevice("Phone", ""),
        "AA:BB:CC:00:00:02": KnownDevice("Laptop", "Computer"),
    }
    assert bad_lines == [5, 6]


def test_parse_device_list_empty() -> None:
    """An empty list is valid."""
    assert parse_device_list("") == ({}, [])


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("192.168.1.0/24", ["192.168.1.0/24"]),
        ("192.168.1.77/24", ["192.168.1.0/24"]),
        ("  10.100.1.0/24   10.1.1.0/24 ", ["10.100.1.0/24", "10.1.1.0/24"]),
        ("192.168.1.1-254", ["192.168.1.1-254"]),
        ("10.0.0-1.1,5,10-20", ["10.0.0-1.1,5,10-20"]),
        ("192.168.1.5", ["192.168.1.5"]),
        ("10.0.0.0/16", ["10.0.0.0/16"]),
    ],
)
def test_parse_targets(value: str, expected: list[str]) -> None:
    """Supported range notations are accepted and CIDR is normalized."""
    assert parse_targets(value) == expected


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ("", "invalid_ip_range"),
        ("   ", "invalid_ip_range"),
        ("192.168.1", "invalid_ip_range"),
        ("192.168.1.300", "invalid_ip_range"),
        ("192.168.1.20-10", "invalid_ip_range"),
        ("192.168.001.5", "invalid_ip_range"),
        ("192.168.1.0/33", "invalid_ip_range"),
        ("fd00::/64", "invalid_ip_range"),
        ("router.local", "invalid_ip_range"),
        ("192.168.1.0/24;rm", "invalid_ip_range"),
        ("10.0.0.0/15", "ip_range_too_large"),
        ("10.0.0.0/16 10.1.0.0/24", "ip_range_too_large"),
        ("10.0-255.0-255.0-1", "ip_range_too_large"),
    ],
)
def test_parse_targets_invalid(value: str, reason: str) -> None:
    """Unscannable ranges raise with the form error key."""
    with pytest.raises(InvalidTargetError) as err:
        parse_targets(value)
    assert err.value.reason == reason


def _ip(address: str) -> int:
    return int(ipaddress.IPv4Address(address))


def test_target_addresses() -> None:
    """Targets expand to the addresses nmap would scan."""
    assert target_addresses(["10.0.0.0/30"]) == {
        _ip("10.0.0.0"),
        _ip("10.0.0.1"),
        _ip("10.0.0.2"),
        _ip("10.0.0.3"),
    }
    assert target_addresses(["10.0.0-1.5,7"]) == {
        _ip("10.0.0.5"),
        _ip("10.0.0.7"),
        _ip("10.0.1.5"),
        _ip("10.0.1.7"),
    }
    assert target_addresses(["192.168.1.9"]) == {_ip("192.168.1.9")}
    assert len(target_addresses(["10.100.1.1-255"])) == 255
    assert len(target_addresses(parse_targets("10.0.0.0/16"))) == 65536


@pytest.mark.parametrize(
    ("first", "second", "overlap"),
    [
        ("10.100.1.0/24", "10.100.1.1-255", True),
        ("10.100.1.0/24", "10.100.1.200", True),
        ("10.100.1.0/25", "10.100.1.128-255", False),
        ("192.168.1.0/24", "10.0.0.0/24 192.168.2.0/24", False),
    ],
)
def test_target_overlap(first: str, second: str, overlap: bool) -> None:
    """Overlapping ranges share addresses; neighbours don't."""
    shared = target_addresses(parse_targets(first)) & target_addresses(
        parse_targets(second)
    )
    assert bool(shared) is overlap


def test_parse_extra_arguments() -> None:
    """Allowed arguments are split like a shell would."""
    assert parse_extra_arguments("") == []
    assert parse_extra_arguments("-T4 --host-timeout 5s --open") == [
        "-T4",
        "--host-timeout",
        "5s",
        "--open",
    ]
    assert parse_extra_arguments('--dns-servers "1.1.1.1"') == [
        "--dns-servers",
        "1.1.1.1",
    ]


@pytest.mark.parametrize(
    "value",
    [
        "-oN out.txt",
        "-oX -",
        "-iL hosts.txt",
        "--script vuln",
        "--datadir /tmp",
        "-T4 '",
    ],
)
def test_parse_extra_arguments_rejected(value: str) -> None:
    """File, script and malformed arguments are rejected."""
    with pytest.raises(InvalidArgumentsError):
        parse_extra_arguments(value)


def test_scan(fake_nmap: FakeNmap) -> None:
    """Hosts are returned sorted numerically, with MAC, vendor and hostname."""
    fake_nmap.hosts["192.168.1.100"] = host(
        "192.168.1.100", "aa:bb:cc:00:01:00", "Lower Case Vendor"
    )
    scanner = NmapScanner("192.168.1.0/24", ["-T4", "--host-timeout", "5s"])

    assert scanner.nmap_version == "7.94"
    assert scanner.arguments == "-sn -T4 --host-timeout 5s"
    assert scanner.scan() == [
        ScannedHost("192.168.1.1", "AA:BB:CC:00:00:01", "Router Co", "router.lan"),
        ScannedHost("192.168.1.2", None, None, None),
        ScannedHost("192.168.1.9", "AA:BB:CC:00:00:09", None, None),
        ScannedHost("192.168.1.10", "BC:14:14:F1:81:1B", "Brother", None),
        ScannedHost("192.168.1.100", "AA:BB:CC:00:01:00", "Lower Case Vendor", None),
    ]
    assert fake_nmap.scans == [
        ("192.168.1.0/24", "-sn -T4 --host-timeout 5s", SCAN_TIMEOUT)
    ]


def test_parse_response_times() -> None:
    """nmap's srtt (microseconds) becomes milliseconds; unmeasured hosts are left out."""
    xml = nmap_xml({"192.168.1.1": "144", "192.168.1.9": "22400", "192.168.1.10": "-1"})
    xml = xml.replace(
        b"</nmaprun>",
        b'<host><address addr="192.168.1.20" addrtype="ipv4"/></host></nmaprun>',
    )
    assert parse_response_times(xml) == {"192.168.1.1": 0.14, "192.168.1.9": 22.4}
    assert parse_response_times(xml.decode()) == {
        "192.168.1.1": 0.14,
        "192.168.1.9": 22.4,
    }


@pytest.mark.parametrize("xml", [b"", "", b"<nmaprun", "not xml"])
def test_parse_response_times_bad_xml(xml: bytes | str) -> None:
    """Output that isn't valid XML gives no response times."""
    assert parse_response_times(xml) == {}


def test_scan_reports_response_time(fake_nmap: FakeNmap) -> None:
    """Each host gets the response time nmap measured, if any."""
    fake_nmap.xml = nmap_xml({"192.168.1.10": "144"})
    hosts = {h.ip: h for h in NmapScanner("192.168.1.0/24", []).scan()}
    assert hosts["192.168.1.10"].response_time == 0.14
    assert hosts["192.168.1.1"].response_time is None


def test_check_nmap_installed(fake_nmap: FakeNmap) -> None:
    """Missing nmap is detected."""
    assert check_nmap_installed()
    fake_nmap.installed = False
    assert not check_nmap_installed()


NEW_MAC = "24:0A:C4:12:34:56"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("  Kitchen plug ", "Kitchen plug"),
        ("", None),
        ("   ", None),
        ("a;b", None),
        ("a\nb", None),
        ("a\rb", None),
        ("a\u2028b", None),
        ("a\u2029b", None),
        ("a\x85b", None),
        ("a\x0bb", None),
        ("a\x0cb", None),
        ("a\x1cb", None),
    ],
)
def test_validate_device_name(name: str, expected: str | None) -> None:
    """Names are stripped; empty names and names that break the list are refused."""
    assert validate_device_name(name) == expected


def test_set_device_name_appends() -> None:
    """A device that isn't listed is added on a new last line."""
    text = "# Printers\nbc:14:14:f1:81:1b;Brother Printer;Printer"
    assert set_device_name(text, NEW_MAC, "Kitchen plug") == (
        "# Printers\nbc:14:14:f1:81:1b;Brother Printer;Printer\n"
        "24:0A:C4:12:34:56;Kitchen plug"
    )


def test_set_device_name_empty_and_trailing_newline() -> None:
    """Appending never leaves a blank line."""
    assert set_device_name("", NEW_MAC, "Plug") == "24:0A:C4:12:34:56;Plug"
    assert set_device_name("aa:bb:cc:00:00:09;Phone\n", NEW_MAC, "Plug") == (
        "aa:bb:cc:00:00:09;Phone\n24:0A:C4:12:34:56;Plug"
    )


def test_set_device_name_renames_in_place() -> None:
    """A listed device is renamed in place, however its MAC is written."""
    text = (
        "# bc:14:14:f1:81:1b;Old\n"
        "BC-14-14-F1-81-1B ; Old name ; Printer\n"
        "\n"
        "aa:bb:cc:00:00:09;Phone"
    )
    assert set_device_name(text, "BC:14:14:F1:81:1B", "Brother") == (
        "# bc:14:14:f1:81:1b;Old\n"
        "BC-14-14-F1-81-1B;Brother;Printer\n"
        "\n"
        "aa:bb:cc:00:00:09;Phone"
    )
    assert set_device_name("aa:bb:cc:00:00:09;Phone", "AA:BB:CC:00:00:09", "Ana") == (
        "aa:bb:cc:00:00:09;Ana"
    )


def test_parse_ignored_list() -> None:
    """One MAC per line, with an optional note; bad lines are reported."""
    text = "# guests\naa:bb:cc:00:00:09 ; Ana's phone\n\nAABBCC000010\nnot-a-mac\n"
    assert parse_ignored_list(text) == (
        {"AA:BB:CC:00:00:09", "AA:BB:CC:00:00:10"},
        [5],
    )
    assert parse_ignored_list("") == (set(), [])


def test_add_ignored() -> None:
    """A MAC is added on its own line, once."""
    assert add_ignored("", "AA:BB:CC:00:00:09") == "AA:BB:CC:00:00:09"
    assert add_ignored("aa:bb:cc:00:00:01", "AA:BB:CC:00:00:09") == (
        "aa:bb:cc:00:00:01\nAA:BB:CC:00:00:09"
    )
    assert add_ignored("aa:bb:cc:00:00:09;guest\n", "AA:BB:CC:00:00:09") == (
        "aa:bb:cc:00:00:09;guest\n"
    )


def test_merge_ignored() -> None:
    """MACs ignored elsewhere while a form was open are kept."""
    shown = "AA:BB:CC:00:00:01"
    current = "AA:BB:CC:00:00:01\nAA:BB:CC:00:00:09"
    assert merge_ignored("", shown, current) == "AA:BB:CC:00:00:09"
    assert merge_ignored("AA:BB:CC:00:00:01", shown, shown) == "AA:BB:CC:00:00:01"
    assert merge_ignored("aa:bb:cc:00:00:09", shown, current) == "aa:bb:cc:00:00:09"
