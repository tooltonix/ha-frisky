"""Tests for time calculations (LIFE-*)."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.frisky.core.models import QuietWindow
from custom_components.frisky.core.schedule import (
    MAX_DURATION,
    MIN_DURATION,
    clamp_duration,
    is_quiet,
    next_occurrence,
    protected_expiry,
    quiet_until,
)

BERLIN = ZoneInfo("Europe/Berlin")
WORK = QuietWindow(time(8), time(17), frozenset(range(5)))
NIGHT = QuietWindow(time(23), time(7))


def local(day: int, hour: int, minute: int = 0) -> datetime:
    """2026-12-<day> in Berlin; 21 is a Monday."""
    return datetime(2026, 12, day, hour, minute, tzinfo=BERLIN)


class TestDuration:
    @pytest.mark.parametrize(
        ("given", "expected"),
        [
            (timedelta(minutes=5), MIN_DURATION),
            (timedelta(hours=30), MAX_DURATION),
            (timedelta(hours=2), timedelta(hours=2)),
        ],
    )
    def test_clamp(self, given: timedelta, expected: timedelta) -> None:  # LIFE-2
        assert clamp_duration(given) == expected


class TestProtection:
    def test_extends_shorter_expiry(self) -> None:  # LIFE-18
        start = datetime(2026, 12, 21, 19, 1, tzinfo=UTC)
        expires = datetime(2026, 12, 21, 21, 0, tzinfo=UTC)
        assert protected_expiry(expires, start, timedelta(hours=2)) == start + timedelta(hours=2)

    def test_never_shortens(self) -> None:
        start = datetime(2026, 12, 21, 19, 1, tzinfo=UTC)
        expires = datetime(2026, 12, 21, 23, 0, tzinfo=UTC)
        assert protected_expiry(expires, start, timedelta(hours=2)) == expires

    def test_zero_hold_disables(self) -> None:
        start = datetime(2026, 12, 21, 19, 1, tzinfo=UTC)
        expires = datetime(2026, 12, 21, 19, 30, tzinfo=UTC)
        assert protected_expiry(expires, start, timedelta(0)) == expires


class TestQuietHours:
    def test_work_window(self) -> None:  # LIFE-13
        assert is_quiet(local(21, 12), (WORK,))
        assert not is_quiet(local(21, 17), (WORK,))
        assert not is_quiet(local(26, 12), (WORK,))  # Saturday

    def test_window_over_midnight(self) -> None:
        assert is_quiet(local(21, 23, 30), (NIGHT,))
        assert is_quiet(local(22, 1), (NIGHT,))
        assert not is_quiet(local(22, 7), (NIGHT,))
        assert not is_quiet(local(21, 22), (NIGHT,))

    def test_midnight_window_belongs_to_start_day(self) -> None:
        friday_night = QuietWindow(time(23), time(7), frozenset({4}))
        assert is_quiet(local(26, 2), (friday_night,))  # Saturday 02:00, started Friday
        assert not is_quiet(local(27, 2), (friday_night,))  # Sunday 02:00, Saturday not listed

    def test_quiet_until(self) -> None:
        assert quiet_until(local(21, 12), (WORK,)) == local(21, 17)
        assert quiet_until(local(22, 1), (NIGHT,)) == local(22, 7)
        assert quiet_until(local(21, 20), (WORK,)) is None

    def test_overlapping_windows_chain(self) -> None:
        early = QuietWindow(time(6), time(8))
        assert quiet_until(local(22, 1), (NIGHT, early)) == local(22, 8)


class TestNextOccurrence:
    def test_later_today(self) -> None:  # LIFE-7
        assert next_occurrence(local(21, 5), time(6)) == local(21, 6)

    def test_tomorrow(self) -> None:
        assert next_occurrence(local(21, 6), time(6)) == local(22, 6)


def test_always_quiet_window_terminates() -> None:
    always = QuietWindow(time(0), time(0))
    assert quiet_until(local(21, 12), (always,)) is not None
