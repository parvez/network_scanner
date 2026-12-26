"""Texts the integration writes itself, in Home Assistant's language."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.translation import async_get_cached_translations

from .const import DOMAIN


@callback
def text(hass: HomeAssistant, key: str, **placeholders: object) -> str:
    """Return a text from the "common" section of the translations.

    Home Assistant loads them with the integration, and uses English for any
    that a language is missing.
    """
    texts = async_get_cached_translations(hass, hass.config.language, "common", DOMAIN)
    return texts.get(f"component.{DOMAIN}.common.{key}", key).format(**placeholders)


@callback
def format_duration(hass: HomeAssistant, seconds: int) -> str:
    """Return a rough duration: minutes under an hour, hours under a day, days."""
    minutes = seconds // 60
    if minutes < 60:
        return text(hass, "minutes", count=max(minutes, 1))
    if (hours := minutes // 60) < 24:
        return text(hass, "hours", count=hours)
    days = hours // 24
    return text(hass, "one_day") if days == 1 else text(hass, "days", count=days)
