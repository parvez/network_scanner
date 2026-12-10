"""Finding Home Assistant's own machine, which nmap lists without a MAC address."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from pathlib import Path
import re

from homeassistant.components import network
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
        try:
            mac = normalize_mac((base / name / "address").read_text().strip())
        except OSError:
            continue
        if mac is not None and mac != _NO_MAC:
            macs[name] = mac
    return macs


async def async_own_addresses(hass: HomeAssistant) -> dict[str, str]:
    """Return each of this machine's IPv4 addresses with its interface's MAC.

    Empty where the interfaces can't be read, for example in a container
    that doesn't share the host's network.
    """
    try:
        adapters = await network.async_get_adapters(hass)
    except (OSError, ValueError, KeyError):
        _LOGGER.debug("Couldn't read the network adapters", exc_info=True)
        return {}
    interfaces = {
        address["address"]: adapter["name"]
        for adapter in adapters
        for address in adapter.get("ipv4", [])
    }
    macs = await hass.async_add_executor_job(
        read_interface_macs, set(interfaces.values())
    )
    return {address: macs[name] for address, name in interfaces.items() if name in macs}
