"""Every UI language has exactly the keys and placeholders of strings.json (I18N-2, I18N-3)."""

from __future__ import annotations

import json
from pathlib import Path
import re
from string import Formatter
from typing import Any

import pytest

BASE = Path(__file__).parents[2] / "custom_components" / "frisky"
LANGUAGES = ["en", "de", "es", "fr", "it", "nl", "pt", "pl"]
PLACEHOLDER = re.compile(r"\{\w+\}")


def _leaves(data: Any, prefix: str = "") -> dict[str, str]:
    if isinstance(data, dict):
        result: dict[str, str] = {}
        for key, value in data.items():
            result |= _leaves(value, f"{prefix}.{key}" if prefix else key)
        return result
    return {prefix: data}


SOURCE = _leaves(json.loads((BASE / "strings.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize("language", LANGUAGES)
def test_same_keys_and_placeholders(language: str) -> None:
    translated = _leaves(
        json.loads((BASE / "translations" / f"{language}.json").read_text(encoding="utf-8"))
    )
    assert set(translated) == set(SOURCE)
    for key, text in SOURCE.items():
        assert sorted(PLACEHOLDER.findall(translated[key])) == sorted(PLACEHOLDER.findall(text)), (
            key
        )


@pytest.mark.parametrize("language", LANGUAGES)
def test_home_assistant_can_parse_every_text(language: str) -> None:
    # I18N-12: Home Assistant uses the same parser and logs an error for plural forms.
    data = json.loads((BASE / "translations" / f"{language}.json").read_text(encoding="utf-8"))
    for key, text in _leaves(data).items():
        for _, name, _, _ in Formatter().parse(text):
            assert name is None or re.fullmatch(r"\w+", name), key


def test_english_translation_equals_source() -> None:
    english = json.loads((BASE / "translations" / "en.json").read_text(encoding="utf-8"))
    assert _leaves(english) == SOURCE


@pytest.mark.parametrize("language", LANGUAGES)
def test_ui_is_gender_neutral(language: str) -> None:
    text = (BASE / "translations" / f"{language}.json").read_text(encoding="utf-8").lower()
    for word in (
        "partnerin",
        "unentschlossenen",
        "ton partenaire",
        "il tuo partner",
        "twój partner",
    ):
        assert word not in text


@pytest.mark.parametrize("section", ["config", "options"])
def test_every_field_has_a_help_text(section: str) -> None:
    # CFG-6; quiet windows 2 and 3 are explained at window 1
    strings = json.loads((BASE / "strings.json").read_text(encoding="utf-8"))
    for step_id, step in strings[section]["step"].items():
        fields = {f for f in step.get("data", {}) if not re.match(r"window_[23]_", f)}
        assert fields <= set(step.get("data_description", {})), step_id


def test_card_texts_exist_and_are_used() -> None:
    # CARD-6: the card finds every text it asks for, and no text is left over.
    source = (BASE / "frontend" / "frisky-card.js").read_text(encoding="utf-8")
    used = set(re.findall(r'_t\(\s*"(\w+)"', source))
    help_keys = re.search(r"HELP = \[(.*?)\]", source)
    assert help_keys is not None
    used |= {f"help_{key}" for key in help_keys[1].split('"')[1::2]}
    used |= {"result_none", "result_match", "result_waiting", "result_accepted"}
    used |= {"accept", "decline", "withdraw", "show_mood", "count_matches"}
    used |= {"stat_matches", "stat_accepted"}
    used |= {"last_7_days", "last_30_days"}
    used |= {"accepted_both", "waiting_for", "accepted_partner"}
    used |= {"help_show_mood", "help_show_mood_both", "help_count_matches"}  # info buttons
    used |= {"help_circle", "help_circle_half", "help_circle_full"}  # info button of the result
    used |= {"help_match_end", "help_withdraw"}
    used |= {"choice_push", "help_choice_push"}
    used |= {"help_choice_push_when", "help_choice_push_both"}
    strings = json.loads((BASE / "strings.json").read_text(encoding="utf-8"))
    assert {f"card_{key}" for key in used} == {
        key
        for key in strings["common"]
        if not key.startswith("options_help_")  # CFG-14
        and key != "not_a_known_phone"  # CFG-10
    }


def test_flow_errors_are_translated_where_they_appear() -> None:
    # CFG-4: the options flow only finds texts under "options"
    strings = json.loads((BASE / "strings.json").read_text(encoding="utf-8"))
    assert set(strings["config"]["error"]) == {
        "name_missing",
        "same_name",
        "user_missing",
        "same_user",
        "phone_missing",
        "same_notify",
    }
    assert set(strings["options"]["error"]) == {
        "invalid_presets",
        "mood_count",
        "invalid_path",
        "invalid_image",
        "same_notify",
        "name_missing",
        "same_name",
        "phone_missing",
        "invalid_placeholder",
    }


@pytest.mark.parametrize("language", LANGUAGES)
def test_menu_titles_have_no_placeholders(language: str) -> None:
    # I18N-14: Home Assistant does not fill them in the title of a menu, only below it
    data = json.loads((BASE / "translations" / f"{language}.json").read_text(encoding="utf-8"))
    for section in ("config", "options"):
        for step_id, step in data[section]["step"].items():
            if "menu_options" in step:
                assert not PLACEHOLDER.findall(step["title"]), step_id
