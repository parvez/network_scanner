"""Tests for loading the dashboard cards."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
import hashlib
from http import HTTPStatus
import json
from pathlib import Path
import re
from typing import Any
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.network_scanner.cards import CARDS_FILE, CARDS_URL
from custom_components.network_scanner.const import (
    DOMAIN,
    SERVICE_IGNORE_DEVICE,
    SERVICE_NAME_DEVICE,
)

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "network_scanner"
SOURCE = (INTEGRATION / "www" / CARDS_FILE).read_text()


async def test_cards_are_served_and_loaded(
    hass: HomeAssistant, hass_client_no_auth: Callable[[], Coroutine[Any, Any, Any]]
) -> None:
    """The cards load on every page, from an address that changes with the version."""
    hass.config.components.add("frontend")
    with patch("custom_components.network_scanner.cards.add_extra_js_url") as add_url:
        assert await async_setup_component(hass, DOMAIN, {})
    version = json.loads((INTEGRATION / "manifest.json").read_text())["version"]
    content = (INTEGRATION / "www" / "network-scanner-cards.js").read_bytes()
    digest = hashlib.sha256(content).hexdigest()[:8]
    add_url.assert_called_once_with(hass, f"{CARDS_URL}?v={version}-{digest}")

    client = await hass_client_no_auth()
    response = await client.get(CARDS_URL)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.content_type
    assert await response.text() == SOURCE


async def test_no_frontend(hass: HomeAssistant) -> None:
    """Without the frontend the integration still sets up, just without cards."""
    with patch("custom_components.network_scanner.cards.add_extra_js_url") as add_url:
        assert await async_setup_component(hass, DOMAIN, {})
    add_url.assert_not_called()


def test_cards_find_the_real_entities() -> None:
    """The cards look entities up by translation key, so the keys must match."""
    kinds = json.loads(re.search(r"const KINDS = (\[.*?\]);", SOURCE)[1])
    entity = json.loads((INTEGRATION / "translations" / "en.json").read_text())[
        "entity"
    ]
    assert set(kinds) == set(entity["sensor"]) | set(entity["button"])


def test_cards_use_the_real_actions() -> None:
    """The buttons on unknown devices call the integration's own actions."""
    called = set(re.findall(rf'callService\("{DOMAIN}", "(\w+)"', SOURCE))
    assert called == {SERVICE_NAME_DEVICE, SERVICE_IGNORE_DEVICE}
