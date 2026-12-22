"""Tests for visible mood states (PRIV-1, PRIV-5, SC-20 … SC-22)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC

import pytest

from custom_components.frisky.core.engine import CoupleState, Engine
from custom_components.frisky.core.models import (
    CoupleSettings,
    PartnerSettings,
)
from custom_components.frisky.core.rules import RuleSet
from custom_components.frisky.core.visibility import (
    HIDDEN,
    NOT_SET,
    own_view,
    visible_mood,
)

from .conftest import A, B, at


def test_sc_99_unset_looks_like_hidden(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    # PRIV-5: without sharing, not even whether a mood is set can be told
    a, b = partners[A], partners[B]
    for mood in (None, "not_tonight", "yes_please", "deleted"):
        assert visible_mood(mood, a, b, rules, reciprocal=True) == HIDDEN
    shown = replace(a, share=True), replace(b, share=True)
    assert visible_mood(None, *shown, rules, reciprocal=True) == NOT_SET


def test_default_hides_everything(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    # SC-20
    assert visible_mood("not_tonight", partners[A], partners[B], rules, reciprocal=True) == HIDDEN


def test_reciprocal_sharing(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    # SC-21
    a = replace(partners[A], share=True)
    b = partners[B]
    assert visible_mood("surprise_me", a, b, rules, reciprocal=True) == HIDDEN
    assert (
        visible_mood("surprise_me", a, replace(b, share=True), rules, reciprocal=True)
        == "🎲 Surprise me"
    )
    assert visible_mood("surprise_me", a, b, rules, reciprocal=False) == "🎲 Surprise me"


def test_sharing_shows_every_mood(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    # PRIV-1: no threshold any more, "Not tonight" is shown as well
    a = replace(partners[A], share=True)
    b = replace(partners[B], share=True)
    assert visible_mood("not_tonight", a, b, rules, reciprocal=True) == "🧊 Not tonight"


def test_unknown_mood_is_not_set(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    a = replace(partners[A], share=True)
    assert visible_mood("deleted", a, partners[B], rules, reciprocal=False) == NOT_SET


# --- the owner's view (SRV-4, PRIV-12) -----------------------------------------------------------


def _engine(rules: RuleSet, partners: dict[str, PartnerSettings]) -> Engine:
    return Engine(partners=partners, rules=rules, settings=CoupleSettings(), tz=UTC)


def _moods(engine: Engine, mood_a: str, mood_b: str) -> CoupleState:
    state = engine.initial_state(at(19))
    state = engine.set_mood(state, A, mood_a, at(19)).state
    state = engine.set_mood(state, B, mood_b, at(19, 5)).state
    return engine.tick(state, at(19, 6)).state


@pytest.mark.parametrize(
    ("own", "other"), [("yes_please", "not_tonight"), ("not_tonight", "yes_please")]
)
def test_sc_75_no_match_looks_the_same_whatever_the_reason(
    rules: RuleSet, partners: dict[str, PartnerSettings], own: str, other: str
) -> None:
    engine = _engine(rules, partners)
    state = _moods(engine, own, other)
    alone = engine.clear_mood(state, B, at(19, 7)).state
    alone = engine.tick(alone, at(19, 9)).state
    assert own_view(state, A) == own_view(alone, A)
    assert own_view(state, A)["outcome"] == "none"
