"""Time calculations: durations, match protection, quiet hours, daily reset (LIFE-*)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, time, timedelta

from .models import QuietWindow

MIN_DURATION = timedelta(minutes=15)
MAX_DURATION = timedelta(hours=24)
_MAX_CHAIN = 14  # windows chained back-to-back are followed at most this often


def clamp_duration(duration: timedelta) -> timedelta:
    """Clamp a mood duration to the allowed range (LIFE-2)."""
    return max(MIN_DURATION, min(MAX_DURATION, duration))


def protected_expiry(expires_at: datetime, anchor: datetime, hold: timedelta) -> datetime:
    """Extend an expiry to at least ``anchor + hold`` (LIFE-18). Never shortens."""
    if hold <= timedelta(0):
        return expires_at
    return max(expires_at, anchor + hold)


def _window_span(window: QuietWindow, start_day: datetime) -> tuple[datetime, datetime]:
    start = start_day.replace(
        hour=window.start.hour, minute=window.start.minute, second=0, microsecond=0
    )
    end = start_day.replace(hour=window.end.hour, minute=window.end.minute, second=0, microsecond=0)
    if end <= start:
        end += timedelta(days=1)
    return start, end


def _active_end(now: datetime, windows: Iterable[QuietWindow]) -> datetime | None:
    """Return the end of the window containing ``now`` (latest end if several), else ``None``."""
    ends: list[datetime] = []
    for window in windows:
        for offset in (0, -1):  # a window may have started yesterday and span midnight
            day = now + timedelta(days=offset)
            if day.weekday() not in window.weekdays:
                continue
            start, end = _window_span(window, day)
            if start <= now < end:
                ends.append(end)
    return max(ends) if ends else None


def is_quiet(now: datetime, windows: Iterable[QuietWindow]) -> bool:
    """Return whether ``now`` (local, tz-aware) lies in a quiet window (LIFE-13)."""
    return _active_end(now, tuple(windows)) is not None


def quiet_until(now: datetime, windows: Iterable[QuietWindow]) -> datetime | None:
    """Return when the current quiet period ends, following adjoining windows (LIFE-15)."""
    windows = tuple(windows)
    end = _active_end(now, windows)
    if end is None:
        return None
    for _ in range(_MAX_CHAIN):
        following = _active_end(end, windows)
        if following is None or following <= end:
            break
        end = following
    return end


def next_occurrence(now: datetime, at: time) -> datetime:
    """Return the next local occurrence of a wall-clock time strictly after ``now`` (LIFE-7)."""
    candidate = now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate
