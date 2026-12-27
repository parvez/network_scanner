"""Tests for the texts: every language is complete and the right one is used."""

from __future__ import annotations

import json
from pathlib import Path
import re
from string import Formatter
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from custom_components.network_scanner.const import (
    CONF_BACK_ALERT_AFTER,
    DOMAIN,
    EVENT_DEVICE_BACK,
)
from custom_components.network_scanner.logbook import async_describe_events
from custom_components.network_scanner.mdns import _LABELS
from custom_components.network_scanner.texts import format_duration, text

from .conftest import (
    NEW_MAC,
    FakeNmap,
    add_new_host,
    entry_with_phones,
    rescan,
    setup_entry,
)

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "network_scanner"
CARDS = (INTEGRATION / "www" / "network-scanner-cards.js").read_text()
CARD_TEXTS = json.loads(re.search(r"const TEXTS = (\{.*?\n\});", CARDS, re.S)[1])
CARD_SERVICES = json.loads(
    re.search(r"const SERVICE_NAMES = (\{.*?\n\});", CARDS, re.S)[1]
)
TRANSLATIONS = {
    path.stem: json.loads(path.read_text())
    for path in (INTEGRATION / "translations").glob("*.json")
}


def flatten(texts: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Return nested texts as one level."""
    flat = {}
    for key, value in texts.items():
        if isinstance(value, dict):
            flat.update(flatten(value, f"{prefix}{key}."))
        else:
            flat[prefix + key] = value
    return flat


def placeholders(value: str) -> set[str]:
    """Return the names of a text's placeholders."""
    return {field for _, field, _, _ in Formatter().parse(value) if field}


@pytest.mark.parametrize("language", TRANSLATIONS)
def test_translations_are_complete(language: str) -> None:
    """Each translation file has every English text, with the same placeholders."""
    english = flatten(TRANSLATIONS["en"])
    translated = flatten(TRANSLATIONS[language])
    assert translated.keys() == english.keys()
    for key, value in translated.items():
        assert value.strip(), key
        assert placeholders(value) == placeholders(english[key]), key


def test_cards_have_the_same_languages() -> None:
    """A language is in both places: the translation files and the cards."""
    assert CARD_TEXTS.keys() == TRANSLATIONS.keys()


@pytest.mark.parametrize("language", CARD_TEXTS)
def test_card_texts_are_complete(language: str) -> None:
    """The cards have every text in each language, with the same placeholders."""
    english = CARD_TEXTS["en"]
    translated = CARD_TEXTS[language]
    assert translated.keys() == english.keys()
    for key, value in translated.items():
        assert isinstance(value, dict) == isinstance(english[key], dict), key
        forms = value if isinstance(value, dict) else {"other": value}
        original = english[key]
        expected = original["other"] if isinstance(original, dict) else original
        assert "other" in forms, key
        for form in forms.values():
            assert form.strip(), key
            assert placeholders(form) == placeholders(expected), key


def test_card_services_exist() -> None:
    """Translated service names are for services the integration knows."""
    for names in CARD_SERVICES.values():
        assert names.keys() <= _LABELS.keys()


@pytest.mark.parametrize(
    ("language", "new_title", "actions", "back_title", "back_message"),
    [
        (
            "de",
            "Neues Gerät in deinem Netzwerk",
            ["Benennen", "Ignorieren"],
            "Wieder in deinem Netzwerk",
            "Unbekanntes Gerät, nach 2 h",
        ),
        (
            "ru",
            "Новое устройство в вашей сети",
            ["Назвать", "Игнорировать"],
            "Снова в вашей сети",
            "Неизвестное устройство, время отсутствия: 2 ч",
        ),
    ],
)
async def test_alert_language(
    hass: HomeAssistant,
    fake_nmap: FakeNmap,
    config_entry: MockConfigEntry,
    phone: tuple[str, list[ServiceCall]],
    language: str,
    new_title: str,
    actions: list[str],
    back_title: str,
    back_message: str,
) -> None:
    """Alerts are in Home Assistant's language."""
    hass.config.language = language
    phone_id, calls = phone
    config_entry = entry_with_phones(config_entry, [phone_id])
    await setup_entry(hass, config_entry)
    add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    data = calls[0].data
    assert data["title"] == new_title
    assert [action["title"] for action in data["data"]["actions"]] == actions

    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_BACK_ALERT_AFTER: 60}
    )
    hass.bus.async_fire(
        EVENT_DEVICE_BACK,
        {
            "config_entry_id": config_entry.entry_id,
            "mac": NEW_MAC,
            "ip": "192.168.1.47",
            "name": "Unknown Device",
            "vendor": "Unknown",
            "hostname": "",
            "away": 7200,
        },
    )
    await hass.async_block_till_done()
    data = calls[-1].data
    assert data["title"] == back_title
    assert data["message"] == f"{back_message}\n192.168.1.47\n{NEW_MAC}"


@pytest.mark.parametrize(
    ("language", "duration", "message"),
    [
        ("de", "3 Tagen", "ist nach 3 Tagen wieder da (192.168.1.47)"),
        ("ru", "3 дн.", "снова в сети, время отсутствия: 3 дн. (192.168.1.47)"),
        # Not translated, so in English.
        ("fi", "3 days", "is back after 3 days (192.168.1.47)"),
    ],
)
async def test_logbook_language(
    hass: HomeAssistant, language: str, duration: str, message: str
) -> None:
    """The logbook uses Home Assistant's language, or English."""
    hass.config.language = language
    assert await async_setup_component(hass, DOMAIN, {})
    assert format_duration(hass, 3 * 86400) == duration

    described = {}
    async_describe_events(
        hass, lambda domain, name, describe: described.update({name: describe})
    )
    entry = described[EVENT_DEVICE_BACK](
        Event(
            EVENT_DEVICE_BACK,
            {"mac": NEW_MAC, "ip": "192.168.1.47", "name": "TV", "away": 3 * 86400},
        )
    )
    assert entry == {"name": "TV", "message": message}


async def test_names_with_braces(hass: HomeAssistant, integration: None) -> None:
    """A device name that looks like a placeholder is shown as it is."""
    assert (
        text(hass, "alert_back_message", name="{duration}", duration="1 h")
        == "{duration}, after 1 h"
    )


def test_macwho_texts() -> None:
    """The card's words for macwho's answers load, and are for known languages."""
    found = re.search(r"const MACWHO_TEXTS = (\{.*?\n\});", CARDS, re.S)
    assert found is not None
    texts = json.loads(found[1])
    assert set(texts) <= set(CARD_TEXTS)
    for words in texts.values():
        assert all(text.strip() and text != english for english, text in words.items())
