"""Tests for moods, rule normalization and outcome evaluation (MOOD-*, MATCH-1 … MATCH-6)."""

from __future__ import annotations

import pytest

from custom_components.frisky.core.defaults import default_moods
from custom_components.frisky.core.models import Mood, Outcome, RuleType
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
        assert [m.mood_id for m in moods] == ["not_tonight", "maybe", "yes_please", "surprise_me"]
        assert [m.name for m in moods] == ["Not tonight", "Maybe", "Yes please", "Surprise me"]
        assert moods[0].blocks_all

    def test_default_moods_are_seeded_in_german(self) -> None:
        assert default_moods("de")[1].name == "Vielleicht"

    def test_unknown_language_falls_back_to_english(self) -> None:
        assert default_moods("xx")[2].name == "Yes please"

    def test_label_includes_emoji(self) -> None:
        assert default_moods("en")[2].label == "🔥 Yes please"
        assert _mood("plain", 0).label == "Plain"


class TestNormalization:
    def test_rules_are_mirrored(self) -> None:  # MATCH-2
        moods = normalize_moods(
            (_mood("x", 0, matches_with=frozenset({"y"})), _mood("y", 1)),
        )
        assert "x" in moods[1].matches_with

    def test_match_wins_over_nudge(self) -> None:  # MATCH-3
        moods = normalize_moods(
            (
                _mood("x", 0, matches_with=frozenset({"y"}), nudge_with=frozenset({"y"})),
                _mood("y", 1),
            ),
        )
        assert "y" not in moods[0].nudge_with
        assert "x" not in moods[1].nudge_with
        assert "x" in moods[1].matches_with

    def test_references_to_unknown_moods_are_dropped(self) -> None:  # MOOD-6
        moods = normalize_moods((_mood("x", 0, matches_with=frozenset({"gone"})), _mood("y", 1)))
        assert moods[0].matches_with == frozenset()

    def test_blocking_mood_with_rules_is_rejected(self) -> None:  # MOOD-5
        with pytest.raises(RuleError, match="blocking_with_rules"):
            normalize_moods(
                (_mood("x", 0, blocks_all=True, matches_with=frozenset({"y"})), _mood("y", 1)),
            )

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
            ("maybe", "yes_please", Outcome.NUDGE),
            ("surprise_me", "maybe", Outcome.NUDGE),
            ("maybe", "maybe", Outcome.NUDGE),
            ("not_tonight", "maybe", Outcome.NONE),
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


class TestRuleSet:
    def test_lookup(self, rules: RuleSet) -> None:
        assert rules.lookup("maybe", "yes_please") is RuleType.NUDGE
        assert rules.lookup("yes_please", "surprise_me") is RuleType.MATCH
        assert rules.lookup("maybe", "maybe") is RuleType.NUDGE
        assert rules.lookup("maybe", "not_tonight") is None

    def test_lowest_matching_mood(self, rules: RuleSet) -> None:  # NOTIF-18
        assert rules.lowest_matching_mood("surprise_me") == "yes_please"
        assert rules.lowest_matching_mood("not_tonight") is None

    def test_undecided_side(self, rules: RuleSet) -> None:  # NOTIF-17
        assert rules.is_lower("maybe", "yes_please")
        assert not rules.is_lower("yes_please", "maybe")
        assert not rules.is_lower("yes_please", "yes_please")

    def test_get(self, rules: RuleSet) -> None:
        assert rules.get("maybe") is not None
        assert rules.get("nope") is None


def test_lookup_unknown_mood(rules: RuleSet) -> None:
    assert rules.lookup("nope", "maybe") is None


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

    assert default_action_labels("de")[Action.IM_IN] == "Bin dabei"
    assert default_action_labels("en")[Action.EXTEND] == "Extend"


class TestFixedRules:
    """Results between built-in moods cannot be changed (MATCH-17, SC-68)."""

    def test_sc_68_stored_rules_between_built_in_moods_are_ignored(self) -> None:
        both = frozenset({"maybe", "yes_please"})
        moods = normalize_moods(
            (
                _mood("maybe", 1, matches_with=both),
                _mood("yes_please", 2, nudge_with=both),
            )
        )
        rules = RuleSet.from_moods(moods)
        assert evaluate("maybe", "maybe", rules) is Outcome.NUDGE
        assert evaluate("maybe", "yes_please", rules) is Outcome.NUDGE
        assert evaluate("yes_please", "yes_please", rules) is Outcome.MATCH

    def test_custom_moods_keep_their_rules(self) -> None:
        moods = (*default_moods("en"), _mood("cuddle", 4, matches_with=frozenset({"maybe"})))
        rules = RuleSet.from_moods(moods)
        assert evaluate("cuddle", "maybe", rules) is Outcome.MATCH
        assert evaluate("cuddle", "yes_please", rules) is Outcome.NONE

    def test_built_in_mood_made_blocking_has_no_rules(self) -> None:  # MATCH-6, MOOD-5
        moods = normalize_moods((_mood("maybe", 1, blocks_all=True), _mood("yes_please", 2)))
        assert moods[0].nudge_with == frozenset()
        assert moods[1].nudge_with == frozenset()
        assert normalize_moods(moods) == moods


def test_upgrade_target(rules: RuleSet) -> None:  # NOTIF-18
    assert rules.upgrade_target("maybe", "surprise_me") == "yes_please"
    assert rules.upgrade_target("maybe", "maybe") == "yes_please"
    lonely = RuleSet.from_moods((_mood("x", 0, nudge_with=frozenset({"x"})), _mood("y", 1)))
    assert lonely.upgrade_target("x", "x") is None
