"""Shared fixtures for the pure core tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.frisky.core.defaults import default_moods
from custom_components.frisky.core.models import Mood, PartnerSettings
from custom_components.frisky.core.rules import RuleSet

A = "partner_a"
B = "partner_b"


def at(hour: int, minute: int = 0, day: int = 21) -> datetime:
    """Return a UTC timestamp on 2026-12-<day> (a Monday for day 21)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


@pytest.fixture
def moods() -> tuple[Mood, ...]:
    """Default moods (MOOD-9)."""
    return default_moods("en")


@pytest.fixture
def rules(moods: tuple[Mood, ...]) -> RuleSet:
    """Rule set of the default moods."""
    return RuleSet.from_moods(moods)


@pytest.fixture
def partners() -> dict[str, PartnerSettings]:
    """Two partners with default settings."""
    return {
        A: PartnerSettings(partner_id=A, default_duration=timedelta(hours=4)),
        B: PartnerSettings(partner_id=B, default_duration=timedelta(hours=4)),
    }
