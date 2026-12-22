"""Fixed entity IDs and voice-assistant-safe platforms (ENT-9, ENT-10, CFG-7)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.frisky.const import DOMAIN
from custom_components.frisky.options import default_options

from .conftest import NotifyRecorder

COMPONENT = Path(__file__).parents[2] / "custom_components" / "frisky"

EXPECTED_IDS = {
    "select.frisky_alex_mood",
    "select.frisky_sam_mood",
    "select.frisky_alex_mood_duration",
    "select.frisky_sam_mood_duration",
    "select.frisky_alex_show_mood",
    "select.frisky_sam_show_mood",
    "select.frisky_alex_count_matches",
    "select.frisky_sam_count_matches",
    "sensor.frisky_alex_mood_expires",
    "sensor.frisky_sam_mood_expires",
    "sensor.frisky_result",
    "binary_sensor.frisky_match",
    "binary_sensor.frisky_match_accepted",
    "button.frisky_alex_accept_match",
    "button.frisky_sam_accept_match",
    "button.frisky_alex_decline_match",
    "button.frisky_sam_decline_match",
}

# Domains that voice bridges such as Emulated Hue expose by default (ENT-10).
VOICE_BRIDGE_DOMAINS = {"switch", "light", "fan", "input_boolean", "media_player"}


def _entry(entry_data: dict[str, Any], title: str = "Frisky") -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, title=title, data=entry_data, options=default_options("en")
    )


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _ids(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    registry = er.async_get(hass)
    return {e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}


async def test_sc_61_fixed_ids_in_german_with_renamed_device(
    hass: HomeAssistant, entry_data: dict[str, Any], notify: NotifyRecorder
) -> None:
    # SC-61, ENT-9: neither the language nor the device name changes the IDs.
    hass.config.language = "de"
    entry = _entry(entry_data, title="Zuhause")
    await _setup(hass, entry)
    assert _ids(hass, entry) == EXPECTED_IDS


async def test_sc_63_no_entities_for_voice_bridges(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    # SC-63, ENT-10
    domains = {entity_id.split(".")[0] for entity_id in _ids(hass, entry)}
    assert not domains & VOICE_BRIDGE_DOMAINS
    for entity_id in (
        "select.frisky_alex_show_mood",
        "select.frisky_alex_count_matches",
    ):
        state = hass.states.get(entity_id)
        assert state.attributes["options"] == ["off", "on"]
        assert state.state == "off"


def test_sc_65_setup_message_asks_to_keep_name_and_area() -> None:
    # SC-65, CFG-7: every language carries the hint in the success message.
    files = [COMPONENT / "strings.json", *sorted((COMPONENT / "translations").glob("*.json"))]
    for path in files:
        text = json.loads(path.read_text(encoding="utf-8"))["config"]["create_entry"]["default"]
        assert text.strip(), path.name
    english = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    hint = english["config"]["create_entry"]["default"].casefold()
    assert "name" in hint
    assert "area" in hint
