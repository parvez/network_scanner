"""Tests for recognizing devices from Home Assistant's device registry."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.network_scanner.recognition import recognize

MAC = "BC:14:14:F1:81:1B"


def add_registry_device(
    hass: HomeAssistant, mac: str = MAC, domains: tuple[str, ...] = ()
) -> dr.DeviceEntry:
    """Add a Shelly device with this MAC and an entity in each domain."""
    other = MockConfigEntry(domain="shelly")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, mac.lower())},
        manufacturer="Shelly",
        model="Plus 1PM",
        name="shellyplus1pm-a8032ab12345",
    )
    for domain in domains:
        er.async_get(hass).async_get_or_create(
            domain, "shelly", f"{mac}-{domain}", config_entry=other, device_id=device.id
        )
    return device


async def test_recognize_unknown_mac(hass: HomeAssistant) -> None:
    """A MAC no integration knows gives nothing."""
    assert recognize(hass, MAC) == {
        "manufacturer": None,
        "model": None,
        "ha_name": None,
        "kind": None,
    }


async def test_recognize_registry_device(hass: HomeAssistant) -> None:
    """Brand, model and name come from the device; the kind from its entities."""
    device = add_registry_device(hass, domains=("switch", "light", "sensor"))
    dr.async_get(hass).async_update_device(device.id, name_by_user="Living room light")
    assert recognize(hass, MAC) == {
        "manufacturer": "Shelly",
        "model": "Plus 1PM",
        "ha_name": "Living room light",
        "kind": "Light",
    }


async def test_recognize_device_without_entities(hass: HomeAssistant) -> None:
    """A device without entities has no kind, and uses its own name."""
    add_registry_device(hass)
    assert recognize(hass, MAC)["kind"] is None
    assert recognize(hass, MAC)["ha_name"] == "shellyplus1pm-a8032ab12345"


async def test_recognize_skips_network_scanners_own_devices(
    hass: HomeAssistant,
) -> None:
    """Home Assistant 2026.8+ keeps one device per integration for a MAC address.

    Recognition takes the other integration's, not Network Scanner's tracker device.
    """
    ours = MockConfigEntry(domain="network_scanner")
    shelly = MockConfigEntry(domain="shelly")
    ours.add_to_hass(hass)
    shelly.add_to_hass(hass)

    def device(entry: MockConfigEntry, manufacturer: str | None) -> SimpleNamespace:
        return SimpleNamespace(
            id=f"{entry.domain}-device",
            config_entry_id=entry.entry_id,
            manufacturer=manufacturer,
            model=None,
            name="Living room light",
            name_by_user=None,
        )

    registry = SimpleNamespace(
        async_get_devices=lambda *, connections: [
            device(ours, None),
            device(shelly, "Shelly"),
        ]
    )
    with patch(
        "custom_components.network_scanner.recognition.dr.async_get",
        return_value=registry,
    ):
        assert recognize(hass, MAC)["manufacturer"] == "Shelly"
