"""nmap scanning and input parsing for the Network Scanner integration.

Nothing in this module imports Home Assistant. The parsing helpers are pure
functions, and NmapScanner is blocking: create it and call its methods from the
executor only.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import ipaddress
import itertools
import re
import shlex
import string
import threading
from xml.etree import ElementTree

import nmap

from . import macwho
from .const import MAX_ADDRESSES, SCAN_TIMEOUT

# Always a ping scan: the integration discovers hosts, it never port scans.
BASE_ARGUMENTS = ("-sn",)

# nmap options that read or write files or run scripts. They have no place in a
# presence scan and would let the options form touch the filesystem.
_FORBIDDEN_ARGUMENT_PREFIXES = (
    "-o",
    "-i",
    "--append-output",
    "--datadir",
    "--excludefile",
    "--resume",
    "--script",
    "--servicedb",
    "--stylesheet",
    "--versiondb",
)

_OCTET_PART = re.compile(r"(\d{1,3})(?:-(\d{1,3}))?")
_MAC_SEPARATORS = re.compile(r"[\s:.\-]")


class InvalidTargetError(ValueError):
    """Raised when an IP range can't be scanned.

    ``reason`` is the config flow error key.
    """

    def __init__(self, reason: str) -> None:
        """Initialize the error."""
        super().__init__(reason)
        self.reason = reason


class InvalidArgumentsError(ValueError):
    """Raised when extra nmap arguments are malformed or not allowed."""


@dataclass(frozen=True, slots=True)
class KnownDevice:
    """A device the user has named in the device list."""

    name: str
    type: str


@dataclass(frozen=True, slots=True)
class ScannedHost:
    """A host that answered the ping scan."""

    ip: str
    mac: str | None
    vendor: str | None
    hostname: str | None
    # Round-trip time nmap measured, in milliseconds.
    response_time: float | None = None


def parse_response_times(xml: str | bytes) -> dict[str, float]:
    """Return the round-trip time nmap measured for each IPv4 address, in ms.

    python-nmap drops the ``<times srtt="…">`` element (microseconds) of its
    XML output, so it's read here. Hosts without a measurement are left out;
    output that isn't valid XML gives an empty result.
    """
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return {}
    times: dict[str, float] = {}
    for host_element in root.iter("host"):
        address = next(
            (
                element.get("addr")
                for element in host_element.iter("address")
                if element.get("addrtype") == "ipv4"
            ),
            None,
        )
        srtt = host_element.find("times")
        try:
            microseconds = int(srtt.get("srtt", "")) if srtt is not None else -1
        except ValueError:
            continue
        if address and microseconds > 0:
            times[address] = round(microseconds / 1000, 2)
    return times


def normalize_mac(value: str) -> str | None:
    """Return ``value`` as an upper-case, colon-separated MAC, or None if invalid.

    Accepts the common notations: ``aa:bb:cc:dd:ee:ff``, ``AA-BB-CC-DD-EE-FF``,
    ``aabb.ccdd.eeff`` and ``aabbccddeeff``.
    """
    digits = _MAC_SEPARATORS.sub("", value).upper()
    if len(digits) != 12 or any(char not in string.hexdigits for char in digits):
        return None
    return ":".join(digits[index : index + 2] for index in range(0, 12, 2))


def parse_device_list(text: str) -> tuple[dict[str, KnownDevice], list[int]]:
    """Parse the device list into known devices keyed by normalized MAC.

    One device per line as ``mac;name;type`` (type optional). Blank lines and
    lines starting with ``#`` are ignored. Returns the devices and the 1-based
    numbers of lines that couldn't be parsed, so the caller decides whether bad
    lines are an error (the options form) or a warning (at runtime).
    """
    devices: dict[str, KnownDevice] = {}
    bad_lines: list[int] = []
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split(";")]
        mac = normalize_mac(parts[0])
        if mac is None or len(parts) < 2 or not parts[1]:
            bad_lines.append(number)
            continue
        devices[mac] = KnownDevice(
            name=parts[1], type=parts[2] if len(parts) > 2 else ""
        )
    return devices, bad_lines


def parse_ignored_list(text: str) -> tuple[set[str], list[int]]:
    """Parse the ignored devices: one MAC per line, optionally ``mac;note``.

    Blank lines and lines starting with ``#`` are skipped. Returns the
    normalized MACs and the 1-based numbers of lines that aren't a valid MAC.
    """
    macs: set[str] = set()
    bad_lines: list[int] = []
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if (mac := normalize_mac(line.split(";")[0].strip())) is None:
            bad_lines.append(number)
            continue
        macs.add(mac)
    return macs, bad_lines


def add_ignored(text: str, mac: str) -> str:
    """Return the ignored list with ``mac`` (normalized) added, if it's missing."""
    if mac in parse_ignored_list(text)[0]:
        return text
    if text and not text.endswith(("\n", "\r")):
        text += "\n"
    return f"{text}{mac}"


def merge_ignored(edited: str, shown: str, current: str) -> str:
    """Return a form's edited ignored list plus MACs ignored since it was shown."""
    added = parse_ignored_list(current)[0] - parse_ignored_list(shown)[0]
    for mac in sorted(added):
        edited = add_ignored(edited, mac)
    return edited


def validate_device_name(name: str) -> str | None:
    """Return ``name`` stripped, or None if it's empty or would break the list.

    A ``;`` would split the name into fields and a line break would split the
    line, so neither is allowed. Line breaks are whatever ``str.splitlines``
    splits on, since that's how the device list is read.
    """
    name = name.strip()
    if not name or ";" in name or len(name.splitlines()) != 1:
        return None
    return name


def set_device_name(text: str, mac: str, name: str) -> str:
    """Return the device list with ``mac`` named ``name``.

    ``mac`` must be normalized and ``name`` valid. Lines for that MAC keep the
    MAC as written and their type; if there are none, ``mac;name`` is added at
    the end. Every other line, including comments, is left as it is.
    """
    lines = text.splitlines(keepends=True)
    found = False
    for index, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split(";")]
        if normalize_mac(parts[0]) != mac:
            continue
        fields = [parts[0], name]
        if len(parts) > 2 and parts[2]:
            fields.append(parts[2])
        ending = raw_line[len(raw_line.rstrip("\r\n")) :]
        lines[index] = ";".join(fields) + ending
        found = True
    if found:
        return "".join(lines)
    if text and not text.endswith(("\n", "\r")):
        text += "\n"
    return f"{text}{mac};{name}"


def merge_device_names(edited: str, shown: str, current: str) -> str:
    """Return a form's edited device list with names saved since it was shown.

    ``shown`` is the list the form displayed, ``edited`` what was submitted,
    and ``current`` the list saved now. A device named or renamed elsewhere in
    the meantime (a phone reply, Name a new device, the name_device action)
    is applied to ``edited``, unless the form changed that device too: then
    the form's version is kept.
    """
    shown_devices = parse_device_list(shown)[0]
    edited_devices = parse_device_list(edited)[0]
    for mac, device in parse_device_list(current)[0].items():
        if shown_devices.get(mac) == device:
            continue
        if edited_devices.get(mac) != shown_devices.get(mac):
            continue
        edited = set_device_name(edited, mac, device.name)
    return edited


def _octet_values(spec: str) -> list[int]:
    """Return the values an nmap octet spec like ``1``, ``1-254`` or ``1,5,10-20`` covers."""
    values: set[int] = set()
    for part in spec.split(","):
        match = _OCTET_PART.fullmatch(part)
        if match is None:
            raise InvalidTargetError("invalid_ip_range")
        low = int(match[1])
        high = int(match[2]) if match[2] is not None else low
        if not low <= high <= 255:
            raise InvalidTargetError("invalid_ip_range")
        values.update(range(low, high + 1))
    return sorted(values)


def parse_targets(value: str) -> list[str]:
    """Validate and normalize the IP range field.

    Accepts IPv4 targets separated by whitespace: CIDR networks
    (``192.168.1.0/24``), single addresses, and nmap octet ranges
    (``192.168.1.1-254``, ``10.0.0-1.1,5``). Raises InvalidTargetError with
    ``invalid_ip_range`` or ``ip_range_too_large``.
    """
    tokens = value.split()
    if not tokens:
        raise InvalidTargetError("invalid_ip_range")

    targets: list[str] = []
    total = 0
    for token in tokens:
        if "/" in token:
            try:
                network = ipaddress.IPv4Network(token, strict=False)
            except ValueError as err:
                raise InvalidTargetError("invalid_ip_range") from err
            total += network.num_addresses
            targets.append(str(network))
            continue

        octets = token.split(".")
        if len(octets) != 4:
            raise InvalidTargetError("invalid_ip_range")
        count = 1
        for octet in octets:
            count *= len(_octet_values(octet))
        total += count
        if count > 1:
            # nmap range syntax is kept exactly as typed.
            targets.append(token)
            continue
        try:
            targets.append(str(ipaddress.IPv4Address(token)))
        except ValueError as err:  # e.g. leading zeros
            raise InvalidTargetError("invalid_ip_range") from err

    if total > MAX_ADDRESSES:
        raise InvalidTargetError("ip_range_too_large")
    return targets


def target_addresses(targets: list[str]) -> set[int]:
    """Return every address that targets from parse_targets cover, as integers.

    Used to spot ranges that overlap; parse_targets caps the total at
    MAX_ADDRESSES, so the set stays small.
    """
    addresses: set[int] = set()
    for target in targets:
        if "/" in target:
            network = ipaddress.IPv4Network(target)
            addresses.update(
                range(int(network.network_address), int(network.broadcast_address) + 1)
            )
            continue
        octets = [_octet_values(octet) for octet in target.split(".")]
        addresses.update(
            first << 24 | second << 16 | third << 8 | fourth
            for first, second, third, fourth in itertools.product(*octets)
        )
    return addresses


def range_unique_id(targets: list[str]) -> str:
    """Return the config entry unique ID for parsed targets.

    Sorted, so the same networks entered in a different order still count as
    the same range.
    """
    return " ".join(sorted(targets))


def parse_extra_arguments(value: str) -> list[str]:
    """Split and check user-supplied nmap arguments.

    Raises InvalidArgumentsError for unbalanced quotes or options that read or
    write files or run scripts.
    """
    try:
        arguments = shlex.split(value)
    except ValueError as err:
        raise InvalidArgumentsError(str(err)) from err
    for argument in arguments:
        if argument.startswith(_FORBIDDEN_ARGUMENT_PREFIXES):
            raise InvalidArgumentsError(argument)
    return arguments


def _ip_sort_key(host: ScannedHost) -> ipaddress.IPv4Address:
    return ipaddress.IPv4Address(host.ip)


class NmapScanner:
    """Blocking python-nmap wrapper; one per config entry.

    Creating it runs ``nmap -V`` and raises ``nmap.PortScannerError`` when nmap
    isn't installed.
    """

    def __init__(
        self, targets: str, extra_arguments: list[str], config_dir: str | None = None
    ) -> None:
        """Initialize the scanner.

        ``config_dir`` is where to look for macwho when it isn't on PATH.
        """
        self._config_dir = config_dir
        self._targets = targets
        self._arguments = shlex.join([*BASE_ARGUMENTS, *extra_arguments])
        self._nmap = nmap.PortScanner()
        # python-nmap keeps results on the instance, so scans must not overlap
        # (for example a scheduled scan and a "Scan now" press).
        self._lock = threading.Lock()

    @property
    def nmap_version(self) -> str:
        """Return the installed nmap version."""
        return ".".join(str(part) for part in self._nmap.nmap_version())

    @property
    def arguments(self) -> str:
        """Return the nmap arguments used for each scan."""
        return self._arguments

    def scan(self) -> list[ScannedHost]:
        """Run one ping scan and return the hosts that answered, sorted by IP."""
        with self._lock:
            self._nmap.scan(
                hosts=self._targets, arguments=self._arguments, timeout=SCAN_TIMEOUT
            )
            response_times = parse_response_times(self._nmap.get_nmap_last_output())
            hosts: list[ScannedHost] = []
            for address in self._nmap.all_hosts():
                result = self._nmap[address]
                ip = result.get("addresses", {}).get("ipv4")
                if not ip:
                    continue
                mac = normalize_mac(result["addresses"].get("mac", ""))
                vendor = None
                if mac is not None:
                    vendor = next(
                        (
                            name
                            for vendor_mac, name in result.get("vendor", {}).items()
                            if normalize_mac(vendor_mac) == mac
                        ),
                        None,
                    )
                hosts.append(
                    ScannedHost(
                        ip=ip,
                        mac=mac,
                        vendor=vendor,
                        hostname=result.hostname() or None,
                        response_time=response_times.get(ip),
                    )
                )
        hosts.sort(key=_ip_sort_key)
        return self._with_macwho_vendors(hosts)

    def _with_macwho_vendors(self, hosts: list[ScannedHost]) -> list[ScannedHost]:
        """Prefer macwho's vendor names, if it is installed."""
        macs = [host.mac for host in hosts if host.mac]
        # Looked up each scan, so installing it needs no restart.
        if not macs or self._config_dir is None:
            return hosts
        if (path := macwho.find(self._config_dir)) is None:
            return hosts
        names = macwho.vendors(path, macs)
        return [
            replace(host, vendor=names[host.mac]) if host.mac in names else host
            for host in hosts
        ]


def check_nmap_installed() -> bool:
    """Return True if the nmap binary can be found and run."""
    try:
        nmap.PortScanner()
    except nmap.PortScannerError:
        return False
    return True
