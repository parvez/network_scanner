"""Finding the services devices announce with mDNS (Bonjour, Zeroconf, Avahi)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from typing import Any

from zeroconf import (
    BadTypeInNameException,
    IPVersion,
    ServiceStateChange,
    Zeroconf,
)
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

from homeassistant.components import zeroconf
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

# Asking for this lists the types of service on the network.
_ALL_TYPES = "_services._dns-sd._udp.local."
# How long to listen for announcements, in seconds.
LISTEN_TIME = 6
# How long a service gets to answer with its address and details, in ms.
LOOKUP_TIMEOUT = 3000

# Readable names for common types; others show their type without the underscore.
_LABELS = {
    "_adisk._tcp": "Time Machine disk",
    "_afpovertcp._tcp": "File sharing (AFP)",
    "_airplay._tcp": "AirPlay",
    "_amzn-wplay._tcp": "Amazon Fire TV",
    "_androidtvremote2._tcp": "Android TV remote",
    "_apple-mobdev2._tcp": "Apple mobile device",
    "_companion-link._tcp": "Apple Companion Link",
    "_esphomelib._tcp": "ESPHome",
    "_googlecast._tcp": "Google Cast",
    "_hap._tcp": "HomeKit",
    "_home-assistant._tcp": "Home Assistant",
    "_http._tcp": "Web page",
    "_https._tcp": "Web page (HTTPS)",
    "_hue._tcp": "Philips Hue",
    "_ipp._tcp": "Printer (IPP)",
    "_ipps._tcp": "Printer (IPPS)",
    "_matter._tcp": "Matter",
    "_matterc._udp": "Matter (ready to pair)",
    "_meshcop._udp": "Thread border router",
    "_mqtt._tcp": "MQTT",
    "_nut._tcp": "Network UPS Tools",
    "_pdl-datastream._tcp": "Printer (raw data)",
    "_plexmediasvr._tcp": "Plex Media Server",
    "_printer._tcp": "Printer (LPR)",
    "_raop._tcp": "AirPlay audio",
    "_rfb._tcp": "Screen sharing (VNC)",
    "_scanner._tcp": "Scanner",
    "_sftp-ssh._tcp": "File transfer (SFTP)",
    "_shelly._tcp": "Shelly",
    "_sleep-proxy._udp": "Sleep Proxy",
    "_smb._tcp": "File sharing (SMB)",
    "_sonos._tcp": "Sonos",
    "_spotify-connect._tcp": "Spotify Connect",
    "_ssh._tcp": "SSH",
    "_uscan._tcp": "Scanner (AirScan)",
    "_uscans._tcp": "Scanner (AirScan, secure)",
    "_workstation._tcp": "Computer",
    "_zwave-js-server._tcp": "Z-Wave JS server",
}


@dataclass(frozen=True, slots=True)
class Service:
    """A service a device announced."""

    type: str
    name: str
    host: str
    # IPv4 addresses first, then IPv6.
    addresses: tuple[str, ...]
    port: int | None
    # The TXT record: extra details the device chose to share.
    details: dict[str, str | None]

    @property
    def key(self) -> tuple[str, str]:
        """Return what identifies the service on the network."""
        return self.type, self.name

    def as_dict(self) -> dict[str, Any]:
        """Return the service as shown in the device lists."""
        return {
            "type": self.type,
            "label": service_label(self.type),
            "name": self.name,
            "host": self.host,
            "addresses": list(self.addresses),
            "port": self.port,
            "details": dict(self.details),
        }


def service_label(service_type: str) -> str:
    """Return a readable name for a type such as ``_ipp._tcp``."""
    return _LABELS.get(service_type) or service_type.partition(".")[0].lstrip("_")


def decode_details(properties: dict[bytes, bytes | None]) -> dict[str, str | None]:
    """Return a TXT record as text; values that aren't text are shown as hex."""
    details: dict[str, str | None] = {}
    for key, value in properties.items():
        text = None
        if value is not None:
            try:
                text = value.decode()
            except UnicodeDecodeError:
                text = value.hex()
            else:
                if not text.isprintable():
                    text = value.hex()
        details[key.decode(errors="replace")] = text
    return details


def _to_service(info: AsyncServiceInfo) -> Service:
    """Convert zeroconf's answer about one service."""
    return Service(
        type=info.type.removesuffix(".").removesuffix(".local"),
        name=info.name.removesuffix(f".{info.type}"),
        host=(info.server or "").removesuffix("."),
        addresses=(
            *info.parsed_addresses(IPVersion.V4Only),
            *info.parsed_addresses(IPVersion.V6Only),
        ),
        port=info.port,
        details=decode_details(info.properties),
    )


async def browse(zc: Zeroconf) -> list[Service]:
    """Listen for every type of service, then look up each one that was found."""
    found: set[tuple[str, str]] = set()
    browsers: dict[str, AsyncServiceBrowser] = {}

    def _service_found(
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
        state_change: ServiceStateChange,
    ) -> None:
        if state_change is not ServiceStateChange.Removed:
            found.add((service_type, name))

    def _type_found(
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
        state_change: ServiceStateChange,
    ) -> None:
        if state_change is ServiceStateChange.Removed or name in browsers:
            return
        try:
            browsers[name] = AsyncServiceBrowser(zc, name, handlers=[_service_found])
        except BadTypeInNameException:
            _LOGGER.debug("Skipping the malformed service type %s", name)

    async def _look_up(service_type: str, name: str) -> Service | None:
        try:
            info = AsyncServiceInfo(service_type, name)
            if not await info.async_request(zc, LOOKUP_TIMEOUT):
                return None
            return _to_service(info)
        except Exception:
            # One odd announcement mustn't hide all the others.
            _LOGGER.debug("Couldn't look up %s", name, exc_info=True)
            return None

    types = AsyncServiceBrowser(zc, _ALL_TYPES, handlers=[_type_found])
    try:
        await asyncio.sleep(LISTEN_TIME)
    finally:
        await types.async_cancel()
        for browser in browsers.values():
            await browser.async_cancel()

    services = await asyncio.gather(*(_look_up(*item) for item in sorted(found)))
    return [service for service in services if service is not None]


async def async_find_services(hass: HomeAssistant) -> list[Service]:
    """Return the services announced on the network; none if that can't be read.

    Uses Home Assistant's own zeroconf instance: a machine shouldn't run two.
    """
    try:
        aiozc = await zeroconf.async_get_async_instance(hass)
        return await browse(aiozc.zeroconf)
    except Exception:
        # Services are extra information: a scan never fails because of them.
        _LOGGER.debug("Couldn't look for services", exc_info=True)
        return []
