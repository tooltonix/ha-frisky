"""Mood validation, symmetric rule set and outcome evaluation (MOOD-*, MATCH-1 … MATCH-6)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from .models import Mood, Outcome, RuleType

MIN_MOODS = 2
MAX_MOODS = 12

# Built-in moods and their fixed results (MATCH-17). Pairs not listed here have no rule.
BUILT_IN_MOODS = frozenset({"not_tonight", "maybe", "yes_please", "surprise_me"})
_FIXED_RULES: Mapping[frozenset[str], RuleType] = {
    frozenset({"maybe"}): RuleType.NUDGE,
    frozenset({"maybe", "yes_please"}): RuleType.NUDGE,
    frozenset({"maybe", "surprise_me"}): RuleType.NUDGE,
    frozenset({"yes_please"}): RuleType.MATCH,
    frozenset({"yes_please", "surprise_me"}): RuleType.MATCH,
    frozenset({"surprise_me"}): RuleType.MATCH,
}


class RuleError(ValueError):
    """Invalid mood configuration. The message is a translation key."""


def _validate(moods: tuple[Mood, ...]) -> None:
    if not MIN_MOODS <= len(moods) <= MAX_MOODS:
        raise RuleError("mood_count")  # MOOD-2
    ids = [m.mood_id for m in moods]
    if len(set(ids)) != len(ids):
        raise RuleError("duplicate_mood")  # MOOD-3
    orders = [m.order for m in moods]
    if len(set(orders)) != len(orders):
        raise RuleError("duplicate_order")
    for mood in moods:
        if mood.blocks_all and (mood.matches_with or mood.nudge_with):
            raise RuleError("blocking_with_rules")  # MOOD-5


def _apply_fixed_rules(
    moods: tuple[Mood, ...], matches: dict[str, set[str]], nudge: dict[str, set[str]]
) -> None:
    """Replace the rules between built-in moods by the fixed ones (MATCH-17)."""
    built_in = {m.mood_id: m for m in moods if m.mood_id in BUILT_IN_MOODS}
    for a, mood_a in built_in.items():
        matches[a] -= BUILT_IN_MOODS
        nudge[a] -= BUILT_IN_MOODS
        for b, mood_b in built_in.items():
            if mood_a.blocks_all or mood_b.blocks_all:
                continue  # MATCH-6
            rule = _FIXED_RULES.get(frozenset({a, b}))
            if rule is RuleType.MATCH:
                matches[a].add(b)
            elif rule is RuleType.NUDGE:
                nudge[a].add(b)


def normalize_moods(moods: Iterable[Mood]) -> tuple[Mood, ...]:
    """Validate moods and make their rules symmetric (MATCH-2) with match precedence (MATCH-3).

    References to unknown moods are dropped (MOOD-6). Pairs of two built-in moods always get
    their fixed rule, whatever is stored (MATCH-17). The result is sorted by order.
    """
    ordered = tuple(sorted(moods, key=lambda m: m.order))
    _validate(ordered)
    known = {m.mood_id for m in ordered}

    matches: dict[str, set[str]] = {m.mood_id: set() for m in ordered}
    nudge: dict[str, set[str]] = {m.mood_id: set() for m in ordered}
    for mood in ordered:
        for other in mood.matches_with & known:
            matches[mood.mood_id].add(other)
            matches[other].add(mood.mood_id)
        for other in mood.nudge_with & known:
            nudge[mood.mood_id].add(other)
            nudge[other].add(mood.mood_id)
    _apply_fixed_rules(ordered, matches, nudge)
    for mood_id in known:
        nudge[mood_id] -= matches[mood_id]

    return tuple(
        replace(
            m,
            matches_with=frozenset(matches[m.mood_id]),
            nudge_with=frozenset(nudge[m.mood_id]),
        )
        for m in ordered
    )


@dataclass(frozen=True, slots=True)
class RuleSet:
    """Normalized moods with fast rule lookup."""

    moods: tuple[Mood, ...]
    by_id: Mapping[str, Mood]

    @classmethod
    def from_moods(cls, moods: Iterable[Mood]) -> RuleSet:
        """Build a rule set from (possibly unnormalized) moods."""
        normalized = normalize_moods(moods)
        return cls(moods=normalized, by_id={m.mood_id: m for m in normalized})

    def get(self, mood_id: str) -> Mood | None:
        """Return a mood by id, or ``None`` if unknown."""
        return self.by_id.get(mood_id)

    def lookup(self, a: str, b: str) -> RuleType | None:
        """Return the rule between two moods, if any."""
        mood = self.by_id.get(a)
        if mood is None:
            return None
        if b in mood.matches_with:
            return RuleType.MATCH
        if b in mood.nudge_with:
            return RuleType.NUDGE
        return None

    def is_lower(self, a: str, b: str) -> bool:
        """Return whether mood ``a`` has a lower order than ``b`` (undecided side, NOTIF-17)."""
        return self.by_id[a].order < self.by_id[b].order

    def lowest_matching_mood(self, other: str) -> str | None:
        """Return the lowest-order mood that matches ``other`` (NOTIF-18)."""
        for mood in self.moods:
            if other in mood.matches_with:
                return mood.mood_id
        return None

    def upgrade_target(self, own: str, other: str) -> str | None:
        """Return the mood *I'm in* switches to, or ``None`` if there is none (NOTIF-18).

        Normally the lowest mood that matches the other partner's. If both are undecided with the
        same mood, no mood may match it; then it is the lowest keener mood that matches itself, so
        the other partner's *I'm in* completes the match.
        """
        target = self.lowest_matching_mood(other)
        if target is not None or own != other:
            return target
        for mood in self.moods:
            if (
                self.is_lower(own, mood.mood_id)
                and mood.mood_id in mood.matches_with
                and other in mood.nudge_with
            ):
                return mood.mood_id
        return None


def evaluate(a: str | None, b: str | None, rules: RuleSet) -> Outcome:
    """Evaluate the outcome of two active moods (MATCH-5, MATCH-6).

    Unknown mood IDs are treated as unset.
    """
    mood_a = rules.get(a) if a else None
    mood_b = rules.get(b) if b else None
    if mood_a is None or mood_b is None:
        return Outcome.NONE
    if mood_a.blocks_all or mood_b.blocks_all:
        return Outcome.NONE
    rule = rules.lookup(mood_a.mood_id, mood_b.mood_id)
    if rule is RuleType.MATCH:
        return Outcome.MATCH
    if rule is RuleType.NUDGE:
        return Outcome.NUDGE
    return Outcome.NONE
