"""Conversion between config entry options and core settings."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import time, timedelta
from typing import Any

from .const import (
    DEFAULT_DURATION_MINUTES,
    DEFAULT_DURATION_PRESETS,
    DEFAULT_MATCH_HOLD_MINUTES,
    OPT_ACTION_LABELS,
    OPT_CLEAR_AFTER_MATCH,
    OPT_DAILY_RESET,
    OPT_DASHBOARD_PATH,
    OPT_DEBOUNCE,
    OPT_DURATION_PRESETS,
    OPT_EXPIRY_REMINDER,
    OPT_LANGUAGE,
    OPT_MATCH_HOLD,
    OPT_MESSAGES,
    OPT_MOODS,
    OPT_PARTNER_SETTINGS,
    OPT_RECIPROCAL,
    OPT_RETENTION,
    OPT_SUMMARY,
    OPT_SUMMARY_TIME,
    P_DEFAULT_DURATION,
    P_QUIET_HOURS,
    P_SELF_CONFIRMATION,
    PARTNER_IDS,
)
from .core.defaults import (
    OLD_MESSAGES,
    default_action_labels,
    default_messages,
    default_moods,
    match_count,
)
from .core.models import CoupleSettings, Mood, PartnerSettings, QuietWindow
from .core.rules import MAX_MOODS, MIN_MOODS, normalize_moods
from .core.statistics import SUMMARY_OFF


def mood_to_dict(mood: Mood) -> dict[str, Any]:
    """Serialize a mood for the options."""
    return {
        "mood_id": mood.mood_id,
        "name": mood.name,
        "emoji": mood.emoji,
        "image": mood.image,
        "order": mood.order,
        "blocks_all": mood.blocks_all,
        "matches_with": sorted(mood.matches_with),
    }


def mood_from_dict(data: Mapping[str, Any]) -> Mood:
    """Deserialize a mood from the options."""
    return Mood(
        mood_id=data["mood_id"],
        name=data["name"],
        order=data["order"],
        emoji=data.get("emoji", ""),
        image=data.get("image", ""),
        blocks_all=data.get("blocks_all", False),
        matches_with=frozenset(data.get("matches_with", ())),
    )


def moods_from_options(options: Mapping[str, Any]) -> tuple[Mood, ...]:
    """Return the configured moods."""
    return tuple(mood_from_dict(m) for m in options[OPT_MOODS])


def moods_to_options(moods: Iterable[Mood]) -> list[dict[str, Any]]:
    """Serialize moods for the options."""
    return [mood_to_dict(m) for m in moods]


def default_partner_options() -> dict[str, Any]:
    """Default per-partner options."""
    return {
        P_DEFAULT_DURATION: DEFAULT_DURATION_MINUTES,
        P_SELF_CONFIRMATION: False,
        P_QUIET_HOURS: [],
    }


def default_options(language: str) -> dict[str, Any]:
    """Seed options in the Home Assistant language (MOOD-9, NOTIF-12, 08 §3)."""
    return {
        OPT_MOODS: moods_to_options(default_moods(language)),
        OPT_PARTNER_SETTINGS: {p: default_partner_options() for p in PARTNER_IDS},
        OPT_MESSAGES: {k.value: v for k, v in default_messages(language).items()},
        OPT_ACTION_LABELS: {k.value: v for k, v in default_action_labels(language).items()},
        OPT_DEBOUNCE: 60,
        OPT_MATCH_HOLD: DEFAULT_MATCH_HOLD_MINUTES,
        OPT_CLEAR_AFTER_MATCH: 0,
        OPT_EXPIRY_REMINDER: 30,
        OPT_DAILY_RESET: None,
        OPT_RECIPROCAL: True,
        OPT_RETENTION: 365,
        OPT_SUMMARY: SUMMARY_OFF,
        OPT_SUMMARY_TIME: "10:00:00",
        OPT_LANGUAGE: language,
        OPT_DURATION_PRESETS: list(DEFAULT_DURATION_PRESETS),
        OPT_DASHBOARD_PATH: "",
    }


def parse_time(value: str | None) -> time | None:
    """Parse ``HH:MM[:SS]``."""
    return time.fromisoformat(value) if value else None


def quiet_windows(data: Iterable[Mapping[str, Any]]) -> tuple[QuietWindow, ...]:
    """Parse quiet hour windows."""
    return tuple(
        QuietWindow(
            start=time.fromisoformat(w["start"]),
            end=time.fromisoformat(w["end"]),
            weekdays=frozenset(int(d) for d in w["weekdays"]),
        )
        for w in data
    )


def partner_settings(
    options: Mapping[str, Any], switches: Mapping[str, Mapping[str, bool]]
) -> dict[str, PartnerSettings]:
    """Build per-partner core settings from options and runtime switches."""
    result: dict[str, PartnerSettings] = {}
    for partner_id in PARTNER_IDS:
        opts = {**default_partner_options(), **options[OPT_PARTNER_SETTINGS].get(partner_id, {})}
        flags = switches.get(partner_id, {})
        result[partner_id] = PartnerSettings(
            partner_id=partner_id,
            default_duration=timedelta(minutes=opts[P_DEFAULT_DURATION]),
            share=flags.get("share", False),
            self_confirmation=opts[P_SELF_CONFIRMATION],
            statistics_consent=flags.get("statistics", False),
            choice_push=flags.get("choice_push", False),
            quiet_hours=quiet_windows(opts[P_QUIET_HOURS]),
        )
    return result


def couple_settings(options: Mapping[str, Any]) -> CoupleSettings:
    """Build per-couple core settings from options."""
    clear_after = options.get(OPT_CLEAR_AFTER_MATCH, 0)
    return CoupleSettings(
        match_hold=timedelta(minutes=options.get(OPT_MATCH_HOLD, DEFAULT_MATCH_HOLD_MINUTES)),
        reciprocal_sharing=options.get(OPT_RECIPROCAL, True),
        expiry_reminder=timedelta(minutes=options.get(OPT_EXPIRY_REMINDER, 30)),
        clear_after_match=timedelta(minutes=clear_after) if clear_after else None,
        daily_reset_time=parse_time(options.get(OPT_DAILY_RESET)),
    )


_REMOVED_OPTIONS = ("nudge_notifications", "record_nudge")


def migrate_from_0_1_0(options: Mapping[str, Any], language: str) -> dict[str, Any]:
    """Replace defaults that v0.1.0 stored; everything the couple changed itself stays (CFG-13)."""
    new = {k: v for k, v in options.items() if k not in _REMOVED_OPTIONS}
    fresh = default_options(options.get(OPT_LANGUAGE, language))
    if new.get(OPT_MATCH_HOLD) == 120:
        new[OPT_MATCH_HOLD] = fresh[OPT_MATCH_HOLD]
    presets = [m for m in new.get(OPT_DURATION_PRESETS, ()) if m != 240]
    new[OPT_DURATION_PRESETS] = presets or fresh[OPT_DURATION_PRESETS]
    partners = new.get(OPT_PARTNER_SETTINGS, {})
    new[OPT_PARTNER_SETTINGS] = {
        pid: {**p, P_DEFAULT_DURATION: 120} if p.get(P_DEFAULT_DURATION) == 240 else p
        for pid, p in partners.items()
    }
    new[OPT_ACTION_LABELS] = fresh[OPT_ACTION_LABELS]  # cannot be edited
    new[OPT_MESSAGES] = {
        key: fresh[OPT_MESSAGES][key] if text in OLD_MESSAGES.get(key, ()) else text
        for key, text in new.get(OPT_MESSAGES, fresh[OPT_MESSAGES]).items()
        if key in fresh[OPT_MESSAGES]
    }
    # *Maybe* and nudges are gone (MATCH-1)
    moods = [mood_from_dict(m) for m in new[OPT_MOODS] if m["mood_id"] != "maybe"]
    if len(moods) < MIN_MOODS:
        new[OPT_MOODS] = fresh[OPT_MOODS]
    else:
        moods.sort(key=lambda m: m.order)
        cuddle = default_moods(options.get(OPT_LANGUAGE, language))[-1]  # new in v0.1.1
        taken = {m.mood_id for m in moods} | {m.name.casefold() for m in moods}
        if len(moods) < MAX_MOODS and taken.isdisjoint({cuddle.mood_id, cuddle.name.casefold()}):
            moods.append(cuddle)
        new[OPT_MOODS] = moods_to_options(
            normalize_moods(replace(m, order=i) for i, m in enumerate(moods))
        )
    return new


def migrate_from_0_1_1(options: Mapping[str, Any], language: str) -> dict[str, Any]:
    """Replace the plural code in stored texts by ``{matches}`` (CFG-13, NOTIF-24)."""
    code = match_count(options.get(OPT_LANGUAGE, language))
    messages = {k: t.replace(code, "{matches}") for k, t in options.get(OPT_MESSAGES, {}).items()}
    return {**options, OPT_MESSAGES: messages}


def migrate_from_0_1_4(options: Mapping[str, Any], language: str) -> dict[str, Any]:
    """Add the text of the message about a choice (CFG-13, NOTIF-25)."""
    fresh = default_options(options.get(OPT_LANGUAGE, language))[OPT_MESSAGES]
    return {**options, OPT_MESSAGES: {**fresh, **options.get(OPT_MESSAGES, {})}}
