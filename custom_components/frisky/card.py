"""Serves the frontend files and loads them on every page (CARD-1, CFG-12)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig  # type: ignore[attr-defined]
from homeassistant.core import HomeAssistant

from .const import DOMAIN

FOLDER = Path(__file__).parent / "frontend"
FILES = ("frisky-card.js", "options-dialog.js")


async def async_setup_card(hass: HomeAssistant) -> None:
    """Register the card and the back button, without a resource to add by hand."""
    for name in FILES:
        file = FOLDER / name
        url = f"/{DOMAIN}/{name}"
        content = await hass.async_add_executor_job(file.read_bytes)
        await hass.http.async_register_static_paths(
            [StaticPathConfig(url, str(file), cache_headers=True)]
        )
        # Browsers keep the file; the checksum makes them fetch a new one after an update.
        checksum = hashlib.sha256(content).hexdigest()[:12]
        add_extra_js_url(hass, f"{url}?v={checksum}")
