"""Finding Home Assistant's own machine, which nmap lists without a MAC address."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from pathlib import Path
import re

import ifaddr

from homeassistant.core import HomeAssistant

from .scanner import normalize_mac

_LOGGER = logging.getLogger(__name__)

# Where Linux shows each network interface's MAC address.
SYS_CLASS_NET = Path("/sys/class/net")
_INTERFACE_NAME = re.compile(r"[A-Za-z0-9_.:@-]+")
_NO_MAC = "00:00:00:00:00:00"


def read_interface_macs(
    names: Iterable[str], base: Path | None = None
) -> dict[str, str]:
    """Return the MAC address of each named interface that has a real one.

    Runs in the executor: it reads files.
    """
    base = SYS_CLASS_NET if base is None else base
    macs: dict[str, str] = {}
    for name in names:
        if not _INTERFACE_NAME.fullmatch(name) or name in (".", ".."):
            continue
        # A labelled address (eth0:1) belongs to its interface (eth0).
        for interface in dict.fromkeys((name, name.partition(":")[0])):
            try:
                mac = normalize_mac((base / interface / "address").read_text().strip())
            except OSError:
                continue
            if mac is not None and mac != _NO_MAC:
                macs[name] = mac
            break
    return macs


def read_own_addresses() -> dict[str, str]:
    """Return each IPv4 address of this machine with its interface's MAC.

    Runs in the executor. The adapters are read afresh each time, so a changed
    address is picked up at the next scan.
    """
    interfaces = {
        address.ip: adapter.name
        for adapter in ifaddr.get_adapters()
        for address in adapter.ips
        if isinstance(address.ip, str)  # IPv4; IPv6 addresses are tuples
    }
    macs = read_interface_macs(set(interfaces.values()))
    return {address: macs[name] for address, name in interfaces.items() if name in macs}


async def async_own_addresses(hass: HomeAssistant) -> dict[str, str]:
    """Return each of this machine's IPv4 addresses with its interface's MAC.

    Empty where the interfaces can't be read, for example in a container
    that doesn't share the host's network.
    """
    try:
        return await hass.async_add_executor_job(read_own_addresses)
    except Exception:
        # ifaddr can raise more than OSError on unusual interfaces (an
        # AssertionError for an IPv4 address without a netmask, for example).
        _LOGGER.debug("Couldn't read the network interfaces", exc_info=True)
        return {}
