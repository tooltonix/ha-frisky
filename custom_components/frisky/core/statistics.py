"""Opt-in match log and its evaluation (10-statistics).

The log never contains moods or partner identities (STAT-6).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, tzinfo
from typing import Any

from .models import MatchLogged

_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SUMMARY_OFF = "off"
SUMMARY_WEEKLY = "weekly"
SUMMARY_MONTHLY = "monthly"
TYPE_MATCH = "match"
TYPE_NUDGE = "nudge"


@dataclass(frozen=True, slots=True)
class StatEntry:
    """One match episode (STAT-5)."""

    started_at: datetime
    ended_at: datetime | None = None
    response: str = "none"
    responded_at: datetime | None = None
    end_reason: str | None = None
    type: str = TYPE_MATCH

    def to_dict(self) -> dict[str, str | None]:
        """Serialize to JSON-compatible data."""
        return {
            "started_at": self.started_at.isoformat(),
            "ended_at": _iso(self.ended_at),
            "response": self.response,
            "responded_at": _iso(self.responded_at),
            "end_reason": self.end_reason,
            "type": self.type,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StatEntry:
        """Deserialize."""
        return cls(
            started_at=datetime.fromisoformat(data["started_at"]),
            ended_at=_dt(data["ended_at"]),
            response=data["response"],
            responded_at=_dt(data["responded_at"]),
            end_reason=data["end_reason"],
            type=data.get("type", TYPE_MATCH),
        )


@dataclass(frozen=True, slots=True)
class MatchLog:
    """Immutable match log."""

    entries: tuple[StatEntry, ...] = ()

    def _open_index(self, type_: str) -> int | None:
        for index in range(len(self.entries) - 1, -1, -1):
            entry = self.entries[index]
            if entry.type == type_:
                return index if entry.ended_at is None else None
        return None

    def _replace(self, index: int, entry: StatEntry) -> MatchLog:
        entries = list(self.entries)
        entries[index] = entry
        return MatchLog(tuple(entries))

    def apply(self, event: MatchLogged, *, consent: bool, record_nudge: bool = False) -> MatchLog:
        """Apply an engine statistics hook. Without consent of both, nothing is recorded.

        Nudge episodes are only recorded with ``record_nudge`` (STAT-7).
        """
        type_ = TYPE_NUDGE if event.kind.startswith("nudge_") else TYPE_MATCH
        kind = event.kind.removeprefix("nudge_")
        if kind == "started":
            allowed = consent and (type_ == TYPE_MATCH or record_nudge)
            return MatchLog((*self.entries, StatEntry(event.at, type=type_))) if allowed else self
        index = self._open_index(type_)
        if index is None:
            return self
        current = self.entries[index]
        if kind == "responded":
            return self._replace(
                index, replace(current, response=event.value, responded_at=event.at)
            )
        return self._replace(index, replace(current, ended_at=event.at, end_reason=event.value))

    def stop_recording(self, now: datetime) -> MatchLog:
        """Close ongoing entries when consent is withdrawn (STAT-3)."""
        log = self
        for type_ in (TYPE_MATCH, TYPE_NUDGE):
            index = log._open_index(type_)
            if index is not None:
                entry = replace(log.entries[index], ended_at=now, end_reason="recording_stopped")
                log = log._replace(index, entry)
        return log

    def prune(self, now: datetime, retention: timedelta) -> MatchLog:
        """Drop entries older than the retention period (STAT-8)."""
        cutoff = now - retention
        return MatchLog(tuple(e for e in self.entries if e.started_at >= cutoff))

    def clear(self) -> MatchLog:
        """Delete everything (STAT-9)."""
        return MatchLog()

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible data."""
        return {"entries": [e.to_dict() for e in self.entries]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MatchLog:
        """Deserialize."""
        return cls(tuple(StatEntry.from_dict(e) for e in data.get("entries", [])))


def summarize(
    log: MatchLog,
    start: date,
    end: date,
    tz: tzinfo,
    *,
    include_entries: bool = True,
    include_nudge: bool = False,
) -> dict[str, Any]:
    """Evaluate the log for a local date range, both inclusive (STAT-11)."""
    in_range = [e for e in log.entries if start <= e.started_at.astimezone(tz).date() <= end]
    selected = [e for e in in_range if e.type == TYPE_MATCH]
    nudge = [e for e in in_range if e.type == TYPE_NUDGE]
    local_starts = [e.started_at.astimezone(tz) for e in selected]
    total = len(selected)
    accepted = sum(e.response == "accepted" for e in selected)
    declined = sum(e.response == "declined" for e in selected)
    durations = [(e.ended_at - e.started_at).total_seconds() / 60 for e in selected if e.ended_at]
    weeks = Counter(f"{s.isocalendar().year}-W{s.isocalendar().week:02d}" for s in local_starts)
    result: dict[str, Any] = {
        "period": {"from": start.isoformat(), "to": end.isoformat()},
        "matches_total": total,
        "matches_per_week": dict(sorted(weeks.items())),
        "matches_per_month": dict(
            sorted(Counter(s.strftime("%Y-%m") for s in local_starts).items())
        ),
        "by_weekday": dict.fromkeys(_WEEKDAYS, 0)
        | dict(Counter(_WEEKDAYS[s.weekday()] for s in local_starts)),
        "by_hour": {str(hour): 0 for hour in range(24)}
        | {str(h): n for h, n in Counter(s.hour for s in local_starts).items()},
        "accepted_total": accepted,
        "declined_total": declined,
        "acceptance_rate": round(accepted / total, 2) if total else None,
        "average_duration_minutes": round(sum(durations) / len(durations)) if durations else None,
        "last_match_at": max(local_starts).isoformat() if local_starts else None,
    }
    if include_nudge:
        result["nudge_total"] = len(nudge)
    if include_entries:
        result["entries"] = [
            {
                "started_at": e.started_at.astimezone(tz).isoformat(),
                "ended_at": e.ended_at.astimezone(tz).isoformat() if e.ended_at else None,
                "response": e.response,
                "responded_at": e.responded_at.astimezone(tz).isoformat()
                if e.responded_at
                else None,
                "end_reason": e.end_reason,
            }
            for e in selected
        ]
    return result


def summary_due(log: MatchLog, interval: str, now: datetime, tz: tzinfo) -> tuple[str, int] | None:
    """Return the summary notification for the period that just ended (STAT-14 … STAT-16).

    The caller invokes this at the configured summary time on Mondays / the 1st of the month.
    """
    today = now.astimezone(tz).date()
    if interval == SUMMARY_WEEKLY:
        start, end, key = today - timedelta(days=7), today - timedelta(days=1), "summary_weekly"
    elif interval == SUMMARY_MONTHLY:
        end = today - timedelta(days=1)
        start, key = end.replace(day=1), "summary_monthly"
    else:
        return None
    count = summarize(log, start, end, tz, include_entries=False)["matches_total"]
    return (key, count) if count else None


def next_summary_at(interval: str, now: datetime, at: time) -> datetime | None:
    """Return the next local summary time: Monday (weekly) or the 1st (monthly)."""
    if interval not in {SUMMARY_WEEKLY, SUMMARY_MONTHLY}:
        return None
    candidate = now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
    for _ in range(40):
        is_day = candidate.weekday() == 0 if interval == SUMMARY_WEEKLY else candidate.day == 1
        if is_day and candidate > now:
            return candidate
        candidate += timedelta(days=1)
    return None  # pragma: no cover - unreachable within 40 days


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None
