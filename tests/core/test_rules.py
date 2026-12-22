"""Tests for moods, rule normalization and outcome evaluation (MOOD-*, MATCH-1 … MATCH-6)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.frisky.core.defaults import default_moods
from custom_components.frisky.core.models import Mood, Outcome
from custom_components.frisky.core.rules import (
    RuleError,
    RuleSet,
    evaluate,
    normalize_moods,
)


def _mood(mood_id: str, order: int, **kwargs: object) -> Mood:
    return Mood(mood_id=mood_id, name=mood_id.title(), order=order, **kwargs)  # type: ignore[arg-type]


class TestDefaults:
    def test_default_moods_are_neutral_examples(self) -> None:
        moods = default_moods("en")
        assert [m.mood_id for m in moods] == [
            "not_tonight",
            "yes_please",
            "surprise_me",
            "just_cuddle",
        ]
        assert [m.name for m in moods] == ["Not tonight", "Yes please", "Surprise me", "Cuddle"]
        assert moods[0].blocks_all

    def test_default_moods_are_seeded_in_german(self) -> None:
        assert default_moods("de")[1].name == "Gerne"

    def test_unknown_language_falls_back_to_english(self) -> None:
        assert default_moods("xx")[1].name == "Yes please"

    def test_label_includes_emoji(self) -> None:
        assert default_moods("en")[1].label == "🔥 Yes please"
        assert _mood("plain", 0).label == "Plain"


class TestNormalization:
    def test_rules_are_mirrored(self) -> None:  # MATCH-2
        moods = normalize_moods(
            (_mood("x", 0, matches_with=frozenset({"y"})), _mood("y", 1)),
        )
        assert "x" in moods[1].matches_with

    def test_references_to_unknown_moods_are_dropped(self) -> None:  # MOOD-6
        moods = normalize_moods((_mood("x", 0, matches_with=frozenset({"gone"})), _mood("y", 1)))
        assert moods[0].matches_with == frozenset({"x"})  # itself, MATCH-4

    def test_blocking_mood_loses_its_matches(self) -> None:  # MOOD-5
        moods = normalize_moods(
            (_mood("x", 0, blocks_all=True, matches_with=frozenset({"y"})), _mood("y", 1)),
        )
        assert [m.matches_with for m in moods] == [frozenset(), frozenset({"y"})]

    @pytest.mark.parametrize("count", [1, 13])
    def test_mood_count_is_limited(self, count: int) -> None:  # MOOD-2
        with pytest.raises(RuleError, match="mood_count"):
            normalize_moods(tuple(_mood(f"m{i}", i) for i in range(count)))

    def test_duplicate_ids_are_rejected(self) -> None:  # MOOD-3
        with pytest.raises(RuleError, match="duplicate_mood"):
            normalize_moods((_mood("x", 0), _mood("x", 1)))

    def test_duplicate_order_is_rejected(self) -> None:
        with pytest.raises(RuleError, match="duplicate_order"):
            normalize_moods((_mood("x", 0), _mood("y", 0)))

    def test_moods_are_sorted_by_order(self) -> None:
        moods = normalize_moods((_mood("b", 2), _mood("a", 1)))
        assert [m.mood_id for m in moods] == ["a", "b"]


class TestEvaluate:
    @pytest.mark.parametrize(
        ("a", "b", "expected"),
        [
            ("yes_please", "surprise_me", Outcome.MATCH),
            ("surprise_me", "yes_please", Outcome.MATCH),
            ("yes_please", "yes_please", Outcome.MATCH),
            ("not_tonight", "surprise_me", Outcome.NONE),
            ("not_tonight", "not_tonight", Outcome.NONE),
            ("not_tonight", "yes_please", Outcome.NONE),
            ("yes_please", "not_tonight", Outcome.NONE),
            ("yes_please", None, Outcome.NONE),
            (None, None, Outcome.NONE),
        ],
    )
    def test_default_matrix(
        self, rules: RuleSet, a: str | None, b: str | None, expected: Outcome
    ) -> None:  # MATCH-5, MATCH-6, 02-moods default rules
        assert evaluate(a, b, rules) is expected

    def test_blocking_overrides_even_a_self_rule(self) -> None:  # MATCH-6
        rules = RuleSet.from_moods(
            (_mood("x", 0, blocks_all=True), _mood("y", 1, matches_with=frozenset({"y"})))
        )
        assert evaluate("x", "y", rules) is Outcome.NONE

    def test_unknown_mood_counts_as_unset(self, rules: RuleSet) -> None:
        assert evaluate("deleted", "yes_please", rules) is Outcome.NONE


def test_get(rules: RuleSet) -> None:
    assert rules.get("yes_please") is not None
    assert rules.get("nope") is None


def test_default_messages() -> None:
    from custom_components.frisky.core.defaults import default_messages  # noqa: PLC0415
    from custom_components.frisky.core.models import NotificationType  # noqa: PLC0415

    assert default_messages("de")[NotificationType.MATCH] == "Es passt 🔥"
    assert default_messages("pt-BR")[NotificationType.MATCH] == "Há sintonia 🔥"


def test_default_action_labels() -> None:
    from custom_components.frisky.core.defaults import (  # noqa: PLC0415
        default_action_labels,
    )
    from custom_components.frisky.core.models import Action  # noqa: PLC0415

    assert default_action_labels("de")[Action.ACCEPT] == "Annehmen"
    assert default_action_labels("en")[Action.EXTEND] == "Extend"


def test_custom_mood_matches_only_what_is_listed() -> None:  # MATCH-1, MATCH-2, MATCH-4
    cuddle = _mood("cuddle", 9, matches_with=frozenset({"yes_please"}))
    rules = RuleSet.from_moods((*default_moods("en"), cuddle))
    assert evaluate("cuddle", "yes_please", rules) is Outcome.MATCH
    assert evaluate("yes_please", "cuddle", rules) is Outcome.MATCH
    assert evaluate("cuddle", "cuddle", rules) is Outcome.MATCH
    assert evaluate("cuddle", "surprise_me", rules) is Outcome.NONE
    assert evaluate("cuddle", "not_tonight", rules) is Outcome.NONE
    assert normalize_moods(rules.moods) == rules.moods


def test_sc_90_cuddle_matches_only_itself() -> None:  # MATCH-17
    listed = tuple(
        replace(m, matches_with=m.matches_with | {"just_cuddle", "yes_please"})
        for m in default_moods("en")
    )
    for rules in (RuleSet.from_moods(default_moods("en")), RuleSet.from_moods(listed)):
        assert evaluate("just_cuddle", "just_cuddle", rules) is Outcome.MATCH
        for other in ("not_tonight", "yes_please", "surprise_me"):
            assert evaluate("just_cuddle", other, rules) is Outcome.NONE
            assert evaluate(other, "just_cuddle", rules) is Outcome.NONE
