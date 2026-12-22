"""Every placeholder in a flow step's texts is supplied by that step (I18N-9, I18N-14).

Home Assistant shows "translation error" for a label whose `{placeholder}` the step lacks.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.frisky.const import DOMAIN

BASE = Path(__file__).parents[2] / "custom_components" / "frisky"
LANGUAGES = ["en", "de", "es", "fr", "it", "nl", "pt", "pl"]
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _texts(data: Any) -> list[str]:
    if isinstance(data, dict):
        return [text for value in data.values() for text in _texts(value)]
    return [data] if isinstance(data, str) else []


def _needed(section: str, step_id: str) -> set[str]:
    needed: set[str] = set()
    for language in LANGUAGES:
        strings = json.loads((BASE / "translations" / f"{language}.json").read_text("utf-8"))
        for text in _texts(strings[section]["step"].get(step_id, {})):
            needed |= set(PLACEHOLDER.findall(text))
    return needed


def _assert_supplied(section: str, result: Any) -> None:
    supplied = set(result.get("description_placeholders") or {})
    missing = _needed(section, result["step_id"]) - supplied
    assert not missing, f"{section}.{result['step_id']}: {sorted(missing)}"


async def test_options_steps_supply_their_placeholders(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["type"] is FlowResultType.MENU
    _assert_supplied("options", flow)
    for step in flow["menu_options"]:
        result = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": step}
        )
        _assert_supplied("options", result)
        if result["type"] is FlowResultType.MENU:
            for sub in result["menu_options"]:
                inner = await hass.config_entries.options.async_init(entry.entry_id)
                await hass.config_entries.options.async_configure(
                    inner["flow_id"], {"next_step_id": step}
                )
                sub_result = await hass.config_entries.options.async_configure(
                    inner["flow_id"], {"next_step_id": sub}
                )
                _assert_supplied("options", sub_result)
                hass.config_entries.options.async_abort(inner["flow_id"])
        if step == "moods":
            edit = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"mood": "__add__"}
            )
            _assert_supplied("options", edit)
            rules = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"name": "Cuddle", "blocks_all": False}
            )
            assert rules["step_id"] == "mood_rules"
            _assert_supplied("options", rules)
        hass.config_entries.options.async_abort(flow["flow_id"])
        flow = await hass.config_entries.options.async_init(entry.entry_id)


async def test_config_steps_supply_their_placeholders(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    _assert_supplied("config", result)
