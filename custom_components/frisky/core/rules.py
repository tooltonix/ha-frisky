"""Mood validation and outcome evaluation (MOOD-*, MATCH-1 … MATCH-6)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from .models import Mood, Outcome

MIN_MOODS = 2
MAX_MOODS = 12

# Whether they are a no is fixed: only *Not tonight* is (MATCH-17).
BUILT_IN_MOODS = frozenset({"not_tonight", "yes_please", "surprise_me", "just_cuddle"})
ONLY_WITH_ITSELF = "just_cuddle"  # matches nothing else, whatever is listed (MATCH-17)


class RuleError(ValueError):
    """Invalid mood configuration. The message is a translation key."""


def _match(a: Mood, b: Mood) -> bool:
    """Whether two moods match; either side may list the other (MATCH-2)."""
    if a.blocks_all or b.blocks_all:
        return False  # MATCH-6
    if a.mood_id == b.mood_id:
        return True  # MATCH-4
    if ONLY_WITH_ITSELF in (a.mood_id, b.mood_id):
        return False
    return b.mood_id in a.matches_with or a.mood_id in b.matches_with


def normalize_moods(moods: Iterable[Mood]) -> tuple[Mood, ...]:
    """Validate moods, sort them by order and store every match on both sides (MATCH-2).

    References to unknown and to blocking moods are dropped (MOOD-5, MOOD-6).
    """
    ordered = tuple(sorted(moods, key=lambda m: m.order))
    if not MIN_MOODS <= len(ordered) <= MAX_MOODS:
        raise RuleError("mood_count")  # MOOD-2
    if len({m.mood_id for m in ordered}) != len(ordered):
        raise RuleError("duplicate_mood")  # MOOD-3
    if len({m.order for m in ordered}) != len(ordered):
        raise RuleError("duplicate_order")
    return tuple(
        replace(m, matches_with=frozenset(o.mood_id for o in ordered if _match(m, o)))
        for m in ordered
    )


@dataclass(frozen=True, slots=True)
class RuleSet:
    """Valid moods with fast lookup."""

    moods: tuple[Mood, ...]
    by_id: Mapping[str, Mood]

    @classmethod
    def from_moods(cls, moods: Iterable[Mood]) -> RuleSet:
        """Build a rule set from moods in any order."""
        normalized = normalize_moods(moods)
        return cls(moods=normalized, by_id={m.mood_id: m for m in normalized})

    def get(self, mood_id: str) -> Mood | None:
        """Return a mood by id, or ``None`` if unknown."""
        return self.by_id.get(mood_id)


def evaluate(a: str | None, b: str | None, rules: RuleSet) -> Outcome:
    """Evaluate the outcome of two active moods (MATCH-1, MATCH-5).

    Unknown mood IDs are treated as unset.
    """
    mood_a = rules.get(a) if a else None
    mood_b = rules.get(b) if b else None
    if mood_a is None or mood_b is None or mood_b.mood_id not in mood_a.matches_with:
        return Outcome.NONE
    return Outcome.MATCH
