"""Tests for visible mood states (PRIV-1, PRIV-5, SC-20 … SC-22)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC

from custom_components.frisky.core.engine import CoupleState, Engine
from custom_components.frisky.core.models import (
    CoupleSettings,
    Outcome,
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


def test_unset_mood_is_not_set(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    assert visible_mood(None, partners[A], partners[B], rules, reciprocal=True) == NOT_SET


def test_default_hides_everything(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    # SC-20
    assert visible_mood("not_tonight", partners[A], partners[B], rules, reciprocal=True) == HIDDEN


def test_reciprocal_sharing(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    # SC-21
    a = replace(partners[A], share=True)
    b = partners[B]
    assert visible_mood("maybe", a, b, rules, reciprocal=True) == HIDDEN
    assert visible_mood("maybe", a, replace(b, share=True), rules, reciprocal=True) == "🤷 Maybe"
    assert visible_mood("maybe", a, b, rules, reciprocal=False) == "🤷 Maybe"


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


def test_sc_75_nudge_is_only_in_the_undecided_partners_view(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    state = _moods(_engine(rules, partners), "yes_please", "maybe")
    assert state.outcome is Outcome.NUDGE
    keen, undecided = own_view(state, A), own_view(state, B)
    assert (keen["outcome"], keen["outcome_since"], keen["can_join"]) == ("none", None, False)
    assert (undecided["outcome"], undecided["can_join"]) == ("nudge", True)
    assert undecided["outcome_since"] == at(19, 6).isoformat()


def test_both_undecided_see_the_nudge(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    state = _moods(_engine(rules, partners), "maybe", "maybe")
    assert own_view(state, A)["outcome"] == own_view(state, B)["outcome"] == "nudge"


def test_nudge_goes_away_with_the_own_mood_at_once(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    # An own change shows at once; a change by the other partner only after the debounce (PRIV-11).
    engine = _engine(rules, partners)
    state = _moods(engine, "maybe", "maybe")
    changed = engine.clear_mood(state, A, at(19, 10)).state
    assert own_view(changed, A)["outcome"] == "none"
    assert own_view(changed, B) == own_view(state, B)


def test_late_nudge_does_not_reveal_when_the_other_became_undecided(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    # PRIV-12: the nudge episode began before A was undecided.
    engine = _engine(rules, partners)
    state = _moods(engine, "yes_please", "maybe")
    state = engine.set_mood(state, A, "maybe", at(20)).state
    state = engine.tick(state, at(20, 1)).state
    assert own_view(state, A)["outcome_since"] == at(20).isoformat()


def test_nudge_survives_storage(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    state = _moods(_engine(rules, partners), "yes_please", "maybe")
    assert CoupleState.from_dict(state.to_dict()) == state
    old = state.to_dict()
    del old["nudged"]  # an optional field
    assert own_view(CoupleState.from_dict(old), B)["outcome"] == "none"
