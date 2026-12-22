"""Tests for the match log and its evaluation (STAT-*, SC-40 … SC-46, SC-57)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from custom_components.frisky.core.models import MatchLogged
from custom_components.frisky.core.statistics import (
    MatchLog,
    StatEntry,
    summarize,
    summary_due,
)

TZ = ZoneInfo("Europe/Berlin")


def t(day: int, hour: int, minute: int = 0, month: int = 11) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=TZ)


def test_sc_40_no_recording_without_both_consents() -> None:
    log = MatchLog()
    log = log.apply(MatchLogged("started", t(6, 21)), consent=False)
    assert log.entries == ()


def test_sc_41_entry_contains_no_identity() -> None:
    log = MatchLog()
    log = log.apply(MatchLogged("started", t(6, 21)), consent=True)
    log = log.apply(MatchLogged("ended", t(6, 22, 10), "changed"), consent=True)
    assert log.entries == (
        StatEntry(started_at=t(6, 21), ended_at=t(6, 22, 10), end_reason="changed"),
    )
    assert set(log.entries[0].to_dict()) == {
        "started_at",
        "ended_at",
        "response",
        "responded_at",
        "end_reason",
        "type",
    }


def test_responses_are_recorded() -> None:
    log = MatchLog()
    log = log.apply(MatchLogged("started", t(6, 21)), consent=True)
    log = log.apply(MatchLogged("responded", t(6, 21, 5), "accepted"), consent=True)
    assert log.entries[0].response == "accepted"
    assert log.entries[0].responded_at == t(6, 21, 5)


def test_sc_44_consent_withdrawn_closes_open_entry() -> None:
    log = MatchLog().apply(MatchLogged("started", t(6, 21)), consent=True)
    log = log.stop_recording(t(6, 21, 30))
    assert log.entries[0].end_reason == "recording_stopped"
    assert log.entries[0].ended_at == t(6, 21, 30)
    assert log.apply(MatchLogged("ended", t(6, 22), "changed"), consent=False) == log


def test_events_without_open_entry_are_ignored() -> None:
    log = MatchLog()
    assert log.apply(MatchLogged("ended", t(6, 22), "changed"), consent=True) == log
    assert log.stop_recording(t(6, 22)) == log


def test_sc_46_retention() -> None:
    log = MatchLog(
        entries=(
            StatEntry(started_at=t(1, 20), ended_at=t(1, 21), end_reason="expired"),
            StatEntry(started_at=t(20, 20), ended_at=t(20, 21), end_reason="expired"),
        )
    )
    pruned = log.prune(t(25, 12), timedelta(days=10))
    assert [e.started_at for e in pruned.entries] == [t(20, 20)]


def test_sc_43_clear() -> None:
    log = MatchLog().apply(MatchLogged("started", t(6, 21)), consent=True)
    assert log.clear().entries == ()


def test_roundtrip() -> None:
    log = MatchLog().apply(MatchLogged("started", t(6, 21)), consent=True)
    assert MatchLog.from_dict(log.to_dict()) == log


def _november() -> MatchLog:
    entries = []
    # 6 matches, 4 on Fridays (6, 13, 20, 27 Nov 2026 are Fridays), 4 accepted, 1 declined
    for day, response in ((6, "accepted"), (13, "accepted"), (20, "accepted"), (27, "accepted")):
        entries.append(
            StatEntry(
                started_at=t(day, 21),
                ended_at=t(day, 22),
                response=response,
                responded_at=t(day, 21, 5),
                end_reason="expired",
            )
        )
    entries.append(
        StatEntry(
            started_at=t(10, 20),
            ended_at=t(10, 20, 30),
            response="declined",
            responded_at=t(10, 20, 30),
            end_reason="declined",
        )
    )
    entries.append(StatEntry(started_at=t(11, 23), ended_at=t(12, 0, 0), end_reason="expired"))
    return MatchLog(entries=tuple(entries))


def test_sc_42_and_57_summary() -> None:
    stats = summarize(_november(), date(2026, 11, 1), date(2026, 11, 30), TZ)
    assert stats["matches_total"] == 6
    assert stats["by_weekday"]["friday"] == 4
    assert stats["accepted_total"] == 4
    assert stats["declined_total"] == 1
    assert stats["acceptance_rate"] == 0.67
    assert stats["by_hour"]["21"] == 4
    assert stats["matches_per_month"] == {"2026-11": 6}
    assert stats["matches_per_week"]["2026-W45"] == 1
    assert stats["average_duration_minutes"] == 55
    assert stats["last_match_at"] == t(27, 21).isoformat()
    assert len(stats["entries"]) == 6
    assert "nudge_total" not in stats


def test_summary_without_entries() -> None:
    stats = summarize(MatchLog(), date(2026, 11, 1), date(2026, 11, 30), TZ, include_entries=False)
    assert stats["matches_total"] == 0
    assert stats["acceptance_rate"] is None
    assert stats["average_duration_minutes"] is None
    assert stats["last_match_at"] is None
    assert "entries" not in stats


def test_summary_period_filter() -> None:
    stats = summarize(_november(), date(2026, 11, 10), date(2026, 11, 12), TZ)
    assert stats["matches_total"] == 2


def test_sc_45_summary_due_monthly() -> None:
    now = datetime(2026, 12, 1, 10, 0, tzinfo=TZ)
    due = summary_due(_november(), "monthly", now, TZ)
    assert due == ("summary_monthly", 6)


def test_sc_45_no_summary_without_matches() -> None:
    now = datetime(2026, 12, 1, 10, 0, tzinfo=TZ)
    assert summary_due(MatchLog(), "monthly", now, TZ) is None


def test_weekly_summary_counts_previous_week() -> None:
    now = datetime(2026, 11, 16, 10, 0, tzinfo=TZ)  # Monday
    assert summary_due(_november(), "weekly", now, TZ) == ("summary_weekly", 3)


def test_summary_off() -> None:
    assert summary_due(_november(), "off", datetime(2026, 12, 1, tzinfo=TZ), TZ) is None


def test_next_summary_at() -> None:
    from datetime import time  # noqa: PLC0415

    from custom_components.frisky.core.statistics import next_summary_at  # noqa: PLC0415

    now = datetime(2026, 11, 18, 12, 0, tzinfo=TZ)  # Wednesday
    assert next_summary_at("weekly", now, time(10)) == datetime(2026, 11, 23, 10, 0, tzinfo=TZ)
    assert next_summary_at("monthly", now, time(10)) == datetime(2026, 12, 1, 10, 0, tzinfo=TZ)
    assert next_summary_at("off", now, time(10)) is None


def test_nudge_recorded_only_when_enabled() -> None:  # STAT-7
    started = MatchLogged("nudge_started", t(6, 20))
    assert MatchLog().apply(started, consent=True).entries == ()
    log = MatchLog().apply(started, consent=True, record_nudge=True)
    log = log.apply(
        MatchLogged("nudge_ended", t(6, 20, 30), "match"), consent=True, record_nudge=True
    )
    log = log.apply(MatchLogged("started", t(6, 20, 30)), consent=True, record_nudge=True)
    assert [e.type for e in log.entries] == ["nudge", "match"]
    assert log.entries[0].end_reason == "match"
    stats = summarize(log, date(2026, 11, 1), date(2026, 11, 30), TZ, include_nudge=True)
    assert stats["matches_total"] == 1
    assert stats["nudge_total"] == 1
    assert "nudge_total" not in summarize(log, date(2026, 11, 1), date(2026, 11, 30), TZ)


def test_open_match_and_nudge_are_tracked_separately() -> None:
    log = MatchLog().apply(MatchLogged("nudge_started", t(6, 20)), consent=True, record_nudge=True)
    log = log.apply(MatchLogged("ended", t(6, 21), "changed"), consent=True, record_nudge=True)
    assert log.entries[0].end_reason is None  # a nudge entry is not closed by a match event


def test_stop_recording_closes_open_nudge() -> None:
    log = MatchLog().apply(MatchLogged("nudge_started", t(6, 20)), consent=True, record_nudge=True)
    assert log.stop_recording(t(6, 21)).entries[0].end_reason == "recording_stopped"


def test_old_entries_without_type_are_matches() -> None:
    data = {
        "entries": [
            {
                "started_at": t(6, 20).isoformat(),
                "ended_at": None,
                "response": "none",
                "responded_at": None,
                "end_reason": None,
            }
        ]
    }
    assert MatchLog.from_dict(data).entries[0].type == "match"
