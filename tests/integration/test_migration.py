"""Options stored by v0.1.0 get the new defaults, own changes stay (CFG-13)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from homeassistant.core import HomeAssistant
import pytest

from custom_components.frisky.core.defaults import OLD_MESSAGES, default_messages
from custom_components.frisky.options import default_options, migrate_from_0_1_0


def _old() -> dict[str, Any]:
    options = deepcopy(default_options("de"))
    options["match_hold_minutes"] = 120
    options["action_labels"]["im_in"] = "Bin dabei"
    options["messages"]["nudge"] = "Dein Schatz hätte Lust 😏"
    options |= {"nudge_notifications": True, "record_nudge": False}
    options["moods"] = options["moods"][:3]  # no *Cuddle* yet
    for mood in options["moods"][1:]:
        mood["order"] += 1
        mood["nudge_with"] = ["maybe"]
    options["moods"].append(
        {
            "mood_id": "maybe",
            "name": "Vielleicht",
            "emoji": "🤷",
            "order": 1,
            "blocks_all": False,
            "matches_with": [],
            "nudge_with": ["maybe", "surprise_me", "yes_please"],
        }
    )
    options["duration_presets"] = [15, 30, 60, 120, 240]
    options["messages"]["accept_pending"] = "Angenommen ✓ – wartet auf deinen Schatz"
    options["messages"]["match_accepted"] = "Match angenommen 🎉"
    options["messages"]["match_declined"] = "Match abgelehnt"
    return options


def test_old_defaults_are_replaced() -> None:
    assert migrate_from_0_1_0(_old(), "de") == default_options("de")


def test_own_changes_stay() -> None:
    options = _old()
    options["match_hold_minutes"] = 45
    options["duration_presets"] = [20, 90]
    options["messages"]["match_declined"] = "Schade"
    options["partner_settings"]["partner_a"]["default_duration_minutes"] = 240
    new = migrate_from_0_1_0(options, "de")
    assert (new["match_hold_minutes"], new["duration_presets"]) == (45, [20, 90])
    assert new["messages"]["match_declined"] == "Schade"
    assert new["partner_settings"]["partner_a"]["default_duration_minutes"] == 120
    assert new["partner_settings"]["partner_b"]["default_duration_minutes"] == 15


def test_only_four_hours_falls_back_to_the_defaults() -> None:
    options = {**_old(), "duration_presets": [240]}
    assert migrate_from_0_1_0(options, "de")["duration_presets"] == [15, 30, 60, 120]


@pytest.mark.parametrize("language", ["en", "de", "es", "fr", "it", "nl", "pt", "pl"])
def test_new_texts_differ_from_the_old_ones(language: str) -> None:
    messages = {k.value: v for k, v in default_messages(language).items()}
    for key, old in OLD_MESSAGES.items():
        assert len(old) == 8
        assert messages[key] not in old


async def test_entry_is_migrated_on_setup(hass: HomeAssistant, entry: Any) -> None:
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(entry, options=_old(), minor_version=1)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 6
    assert entry.options["match_hold_minutes"] == 30


def test_custom_moods_keep_their_matches() -> None:
    options = _old()
    cuddle = {
        "mood_id": "cuddle",
        "name": "Kuscheln",
        "order": 9,
        "matches_with": ["maybe", "yes_please"],
    }
    options["moods"].append(cuddle)
    moods = {m["mood_id"]: m for m in migrate_from_0_1_0(options, "de")["moods"]}
    assert "maybe" not in moods
    assert moods["cuddle"]["matches_with"] == ["cuddle", "yes_please"]


def test_too_few_moods_left_brings_the_defaults_back() -> None:
    options = _old()
    options["moods"] = [m for m in options["moods"] if m["mood_id"] in ("maybe", "yes_please")]
    assert migrate_from_0_1_0(options, "de")["moods"] == default_options("de")["moods"]


def test_cuddle_is_added_once() -> None:  # CFG-13
    moods = migrate_from_0_1_0(_old(), "de")["moods"]
    assert (moods[-1]["mood_id"], moods[-1]["name"]) == ("just_cuddle", "Kuscheln")
    again = migrate_from_0_1_0({**_old(), "moods": moods}, "de")["moods"]
    assert again == moods

    options = _old()  # the couple already has such a mood
    options["moods"].append({"mood_id": "kuscheln", "name": "Kuscheln", "order": 9})
    ids = [m["mood_id"] for m in migrate_from_0_1_0(options, "de")["moods"]]
    assert "kuscheln" in ids
    assert "just_cuddle" not in ids


async def test_sc_96_plural_code_of_0_1_1_is_replaced(hass: HomeAssistant, entry: Any) -> None:
    # NOTIF-24: only the untouched seed text; own texts stay and keep working
    old = "This week: {count, plural, one {# match} other {# matches}} 🔥"
    own = "Hey: {count, plural, one {# time} other {# times}}"
    seed = entry.options["messages"]["summary_weekly"]
    messages = {**entry.options["messages"], "summary_weekly": old, "summary_monthly": own}
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "messages": messages}, minor_version=4
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 6
    assert entry.options["messages"]["summary_weekly"] == seed
    assert entry.options["messages"]["summary_monthly"] == own


async def test_text_about_a_choice_is_added(hass: HomeAssistant, entry: Any) -> None:
    # CFG-13, NOTIF-25: stored by v0.1.4 without it
    messages = {**entry.options["messages"], "match": "Hello"}
    del messages["partner_chose"]
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "messages": messages}, minor_version=5
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 6
    assert entry.options["messages"]["partner_chose"] == "Your turn: pick your mood 😊"
    assert entry.options["messages"]["match"] == "Hello"
