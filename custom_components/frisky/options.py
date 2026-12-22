"""Conversion between config entry options and core settings."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import time, timedelta
from typing import Any

from .const import (
    DEFAULT_DURATION_MINUTES,
    DEFAULT_DURATION_PRESETS,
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
    OPT_NUDGE_NOTIFICATIONS,
    OPT_PARTNER_SETTINGS,
    OPT_RECIPROCAL,
    OPT_RECORD_NUDGE,
    OPT_RETENTION,
    OPT_SUMMARY,
    OPT_SUMMARY_TIME,
    P_DEFAULT_DURATION,
    P_QUIET_HOURS,
    P_SELF_CONFIRMATION,
    PARTNER_IDS,
)
from .core.defaults import default_action_labels, default_messages, default_moods
from .core.models import CoupleSettings, Mood, PartnerSettings, QuietWindow
from .core.statistics import SUMMARY_OFF


def mood_to_dict(mood: Mood) -> dict[str, Any]:
    """Serialize a mood for the options."""
    return {
        "mood_id": mood.mood_id,
        "name": mood.name,
        "emoji": mood.emoji,
        "order": mood.order,
        "blocks_all": mood.blocks_all,
        "matches_with": sorted(mood.matches_with),
        "nudge_with": sorted(mood.nudge_with),
    }


def mood_from_dict(data: Mapping[str, Any]) -> Mood:
    """Deserialize a mood from the options."""
    return Mood(
        mood_id=data["mood_id"],
        name=data["name"],
        order=data["order"],
        emoji=data.get("emoji", ""),
        blocks_all=data.get("blocks_all", False),
        matches_with=frozenset(data.get("matches_with", ())),
        nudge_with=frozenset(data.get("nudge_with", ())),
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
        OPT_MATCH_HOLD: 120,
        OPT_CLEAR_AFTER_MATCH: 0,
        OPT_EXPIRY_REMINDER: 30,
        OPT_DAILY_RESET: None,
        OPT_RECIPROCAL: True,
        OPT_NUDGE_NOTIFICATIONS: True,
        OPT_RETENTION: 365,
        OPT_SUMMARY: SUMMARY_OFF,
        OPT_SUMMARY_TIME: "10:00:00",
        OPT_LANGUAGE: language,
        OPT_RECORD_NUDGE: False,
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
            quiet_hours=quiet_windows(opts[P_QUIET_HOURS]),
        )
    return result


def couple_settings(options: Mapping[str, Any]) -> CoupleSettings:
    """Build per-couple core settings from options."""
    clear_after = options.get(OPT_CLEAR_AFTER_MATCH, 0)
    return CoupleSettings(
        match_hold=timedelta(minutes=options.get(OPT_MATCH_HOLD, 120)),
        reciprocal_sharing=options.get(OPT_RECIPROCAL, True),
        nudge_notifications=options.get(OPT_NUDGE_NOTIFICATIONS, True),
        expiry_reminder=timedelta(minutes=options.get(OPT_EXPIRY_REMINDER, 30)),
        clear_after_match=timedelta(minutes=clear_after) if clear_after else None,
        daily_reset_time=parse_time(options.get(OPT_DAILY_RESET)),
    )
