"""Loading the integration's dashboard cards into Home Assistant's frontend."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARDS_FILE = "network-scanner-cards.js"
CARDS_URL = f"/{DOMAIN}/{CARDS_FILE}"


async def async_setup_cards(hass: HomeAssistant) -> None:
    """Serve the cards and load them on every page, with nothing to configure.

    Home Assistant can run without its frontend; then there's nothing to do.
    """
    if "frontend" not in hass.config.components:
        _LOGGER.debug("No frontend, so the dashboard cards aren't loaded")
        return
    path = Path(__file__).parent / "www" / CARDS_FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARDS_URL, str(path), cache_headers=True)]
    )
    # The version makes browsers fetch the cards again after an update. A beta
    # has the same one as the release, so it takes a part of the content as well.
    integration = await async_get_integration(hass, DOMAIN)
    content = await hass.async_add_executor_job(path.read_bytes)
    digest = hashlib.sha256(content).hexdigest()[:8]
    add_extra_js_url(hass, f"{CARDS_URL}?v={integration.version}-{digest}")
