"""The couple state machine.

The engine is a set of pure functions over an immutable :class:`CoupleState`. Every command
returns a new state plus a list of effects (notifications, events, statistics hooks) that the
Home Assistant adapter carries out. Time-driven behaviour (debounce, expiry, reminders, quiet
hours, daily reset, clear-after-match) is handled by :meth:`Engine.tick`; the adapter only has
to schedule one timer at :meth:`Engine.next_wakeup`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, tzinfo
from typing import Any

from .models import (
    Action,
    ActiveMood,
    ChangeCause,
    CoupleSettings,
    Effect,
    FireEvent,
    MatchLogged,
    NotificationType,
    Notify,
    Outcome,
    PartnerEpisode,
    PartnerSettings,
    PendingMood,
    RemoveNotification,
    Response,
)
from .rules import RuleSet, evaluate
from .schedule import (
    MAX_DURATION,
    clamp_duration,
    next_occurrence,
    protected_expiry,
    quiet_until,
)

EVENT_OUTCOME_CHANGED = "outcome_changed"
EVENT_MATCH_ACCEPTED = "match_accepted"

# LIFE-16: collapse order for held notifications, most relevant first.
_PRIORITY = (
    NotificationType.MATCH_DECLINED,
    NotificationType.MATCH_ACCEPTED,
    NotificationType.MATCH,
    NotificationType.ACCEPT_PENDING,
    NotificationType.MATCH_ENDED,
    NotificationType.PARTNER_CHOSE,
    NotificationType.EXPIRY_REMINDER,
    NotificationType.SELF_CONFIRMATION,
    NotificationType.SUMMARY_MONTHLY,
    NotificationType.SUMMARY_WEEKLY,
)

_OUTCOME_TYPES = frozenset(
    {
        NotificationType.ACCEPT_PENDING,
        NotificationType.MATCH,
        NotificationType.MATCH_ACCEPTED,
        NotificationType.MATCH_DECLINED,
        NotificationType.MATCH_ENDED,
    }
)

_REMOVED = "nudge"  # outcome and notification type of v0.1.0

_END_REASON = {
    ChangeCause.ACTIVE: "changed",
    ChangeCause.EXPIRED: "expired",
    ChangeCause.RESET: "reset",
    ChangeCause.CLEARED_AFTER_MATCH: "cleared_after_match",
    ChangeCause.DECLINED: "declined",
    ChangeCause.SYSTEM: "changed",
}


@dataclass(frozen=True, slots=True)
class HeldNotification:
    """A notification postponed by quiet hours (LIFE-14)."""

    type: NotificationType
    release_at: datetime
    actions: tuple[Action, ...] = ()
    data: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class CoupleState:
    """Runtime state of one couple (STORE-1 schema v1)."""

    moods: Mapping[str, ActiveMood | None]
    episode: Mapping[str, PartnerEpisode]
    held: Mapping[str, tuple[HeldNotification, ...]]
    outcome: Outcome = Outcome.NONE
    outcome_since: datetime | None = None
    match_started_at: datetime | None = None
    response_result: Response = Response.NONE
    change_cause: ChangeCause = ChangeCause.SYSTEM
    evaluate_at: datetime | None = None
    next_reset_at: datetime | None = None
    # The moods the current match is based on; None once a partner cleared theirs (MATCH-18).
    match_moods: Mapping[str, str | None] = field(default_factory=dict)
    # When the match ends if nobody does anything (LIFE-20).
    match_until: datetime | None = None
    # Moods just picked that their owner can still cancel or apply at once (LIFE-22).
    pending: Mapping[str, PendingMood] = field(default_factory=dict)

    def settled_mood(self, partner_id: str) -> ActiveMood | None:
        """Return the mood without a choice that can still be cancelled (LIFE-22)."""
        pending = self.pending.get(partner_id)
        return pending.previous if pending else self.moods.get(partner_id)

    def chose_again(self, partner_id: str) -> bool:
        """Whether the partner picked another mood since the match began (MATCH-18)."""
        if self.outcome is not Outcome.MATCH or partner_id not in self.match_moods:
            return False
        mood = self.moods.get(partner_id)
        return mood is None or mood.mood_id != self.match_moods[partner_id]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible data."""
        return {
            "moods": {p: None if m is None else _mood_to_dict(m) for p, m in self.moods.items()},
            "episode": {
                p: {
                    "notified_match": e.notified_match,
                    "response": e.response.value,
                }
                for p, e in self.episode.items()
            },
            "held": {
                p: [
                    {
                        "type": h.type.value,
                        "release_at": h.release_at.isoformat(),
                        "actions": [a.value for a in h.actions],
                        "data": dict(h.data),
                    }
                    for h in held
                ]
                for p, held in self.held.items()
            },
            "outcome": self.outcome.value,
            "outcome_since": _iso(self.outcome_since),
            "match_started_at": _iso(self.match_started_at),
            "response_result": self.response_result.value,
            "change_cause": self.change_cause.value,
            "evaluate_at": _iso(self.evaluate_at),
            "next_reset_at": _iso(self.next_reset_at),
            "match_moods": dict(self.match_moods),
            "match_until": _iso(self.match_until),
            "pending": {
                p: {
                    "since": item.since.isoformat(),
                    "until": item.until.isoformat(),
                    "previous": _mood_to_dict(item.previous) if item.previous else None,
                }
                for p, item in self.pending.items()
            },
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CoupleState:
        """Deserialize data produced by :meth:`to_dict`, also by v0.1.0 (STORE-6)."""
        return cls(
            moods={p: None if m is None else _mood_from_dict(m) for p, m in data["moods"].items()},
            episode={
                p: PartnerEpisode(
                    notified_match=e["notified_match"],
                    response=Response(e["response"]),
                )
                for p, e in data["episode"].items()
            },
            held={
                p: tuple(
                    HeldNotification(
                        type=NotificationType(h["type"]),
                        release_at=datetime.fromisoformat(h["release_at"]),
                        actions=tuple(Action(a) for a in h["actions"]),
                        data=dict(h["data"]),
                    )
                    for h in held
                    if h["type"] != _REMOVED
                )
                for p, held in data["held"].items()
            },
            outcome=Outcome.NONE if data["outcome"] == _REMOVED else Outcome(data["outcome"]),
            outcome_since=_dt(data["outcome_since"]),
            match_started_at=_dt(data["match_started_at"]),
            response_result=Response(data["response_result"]),
            change_cause=ChangeCause(data["change_cause"]),
            evaluate_at=_dt(data["evaluate_at"]),
            next_reset_at=_dt(data["next_reset_at"]),
            match_moods=dict(data.get("match_moods", {})),
            match_until=_dt(data.get("match_until")),
            pending={
                p: PendingMood(
                    since=datetime.fromisoformat(item["since"]),
                    until=datetime.fromisoformat(item["until"]),
                    previous=_mood_from_dict(item["previous"]) if item["previous"] else None,
                )
                for p, item in data.get("pending", {}).items()
            },
        )


@dataclass(frozen=True, slots=True)
class Result:
    """New state and the effects the adapter must carry out."""

    state: CoupleState
    effects: tuple[Effect, ...] = ()


class _Tx:
    """Collects state changes and effects for one command."""

    def __init__(self, engine: Engine, state: CoupleState) -> None:
        self.engine = engine
        self.moods = dict(state.moods)
        self.episode = dict(state.episode)
        self.held = {p: list(h) for p, h in state.held.items()}
        self.pending = dict(state.pending)
        self.state = state
        self.effects: list[Effect] = []

    def update(self, **changes: Any) -> None:
        self.state = replace(self.state, **changes)

    def result(self) -> Result:
        state = replace(
            self.state,
            moods=self.moods,
            episode=self.episode,
            held={p: tuple(h) for p, h in self.held.items()},
            pending={p: item for p, item in self.pending.items() if self.moods.get(p) is not None},
        )
        state = replace(state, match_until=self.engine.match_until(state))
        return Result(state=state, effects=tuple(self.effects))

    # --- notifications ---------------------------------------------------------------------

    def notify(
        self,
        partner_id: str,
        type_: NotificationType,
        now: datetime,
        actions: tuple[Action, ...] = (),
        data: Mapping[str, str] | None = None,
    ) -> None:
        """Send now, or hold during the partner's quiet hours (LIFE-14)."""
        windows = self.engine.partners[partner_id].quiet_hours
        until = quiet_until(self.engine.local(now), windows) if windows else None
        if until is not None:
            self.held[partner_id].append(
                HeldNotification(type_, until.astimezone(now.tzinfo), actions, dict(data or {}))
            )
            return
        self.deliver(partner_id, type_, actions, data)

    def deliver(
        self,
        partner_id: str,
        type_: NotificationType,
        actions: tuple[Action, ...] = (),
        data: Mapping[str, str] | None = None,
    ) -> None:
        self.effects.append(Notify(partner_id, type_, actions, dict(data or {})))
        episode = self.episode[partner_id]
        if type_ is NotificationType.MATCH:
            self.episode[partner_id] = replace(episode, notified_match=True)

    def remove(self, partner_id: str) -> None:
        """Remove the outcome notification from the device and drop held ones (NOTIF-21)."""
        self.effects.append(RemoveNotification(partner_id))
        self.held[partner_id] = [h for h in self.held[partner_id] if h.type not in _OUTCOME_TYPES]


class Engine:
    """Pure decision logic for one couple."""

    def __init__(
        self,
        *,
        partners: Mapping[str, PartnerSettings],
        rules: RuleSet,
        settings: CoupleSettings,
        tz: tzinfo,
        debounce: timedelta = timedelta(seconds=60),
    ) -> None:
        """Create an engine for exactly two partners."""
        if len(partners) != 2:
            raise ValueError("partner_count")
        self.partners = dict(partners)
        self.rules = rules
        self.settings = settings
        self.tz = tz
        self.debounce = debounce

    # --- helpers -------------------------------------------------------------------------------

    def local(self, now: datetime) -> datetime:
        """Convert to the instance time zone."""
        return now.astimezone(self.tz)

    def other(self, partner_id: str) -> str:
        """Return the other partner's ID."""
        return next(p for p in self.partners if p != partner_id)

    def _remind_at(self, expires_at: datetime, reference: datetime) -> datetime | None:
        lead = self.settings.expiry_reminder
        if lead <= timedelta(0) or expires_at - reference <= lead:
            return None  # LIFE-11
        return expires_at - lead

    def _with_expiry(self, mood: ActiveMood, expires_at: datetime, now: datetime) -> ActiveMood:
        return replace(
            mood,
            expires_at=expires_at,
            remind_at=self._remind_at(expires_at, now),
            extended=False,
        )

    def initial_state(self, now: datetime) -> CoupleState:
        """Return an empty state."""
        reset = self.settings.daily_reset_time
        return CoupleState(
            moods=dict.fromkeys(self.partners),
            episode={p: PartnerEpisode() for p in self.partners},
            held=dict.fromkeys(self.partners, ()),
            next_reset_at=next_occurrence(self.local(now), reset) if reset else None,
        )

    # --- commands --------------------------------------------------------------------------------

    def set_mood(
        self,
        state: CoupleState,
        partner_id: str,
        mood_id: str,
        now: datetime,
        *,
        duration: timedelta | None = None,
        until: datetime | None = None,
        keep_end: bool = False,
    ) -> Result:
        """Set a partner's mood (LIFE-2, LIFE-4). Evaluation follows after debounce (LIFE-9).

        With ``keep_end`` a running mood keeps its end, and picking the same one changes nothing
        (LIFE-21).
        """
        tx = _Tx(self, state)
        running = state.moods.get(partner_id) if keep_end else None
        if running is None:
            self._set(tx, partner_id, mood_id, now, duration=duration, until=until)
        elif running.mood_id == mood_id:
            return tx.result()
        else:
            self._activate(tx, partner_id, replace(running, mood_id=mood_id), now)
        if self.debounce <= timedelta(0):
            self._evaluate(tx, now)
        return tx.result()

    def apply_pending(self, state: CoupleState, partner_id: str, now: datetime) -> Result:
        """End the own waiting time now (LIFE-23). The other partner's still counts."""
        tx = _Tx(self, state)
        pending = tx.pending.pop(partner_id, None)
        if pending is not None:
            self._stop_waiting(tx, pending, now)
            self._tell_choice(tx, partner_id, pending.previous, now)
        return tx.result()

    def cancel_pending(self, state: CoupleState, partner_id: str, now: datetime) -> Result:
        """Bring back what was set before the choice, as if it never happened (LIFE-24)."""
        tx = _Tx(self, state)
        pending = tx.pending.pop(partner_id, None)
        if pending is None:
            return tx.result()
        previous = pending.previous
        if previous is not None and previous.expires_at <= now:
            previous = None
            tx.update(change_cause=ChangeCause.EXPIRED)
        tx.moods[partner_id] = previous
        self._stop_waiting(tx, pending, now)
        if (
            tx.state.outcome is Outcome.MATCH
            and tx.state.response_result is Response.NONE
            and all(e.response is Response.ACCEPTED for e in tx.episode.values())
            and not self._chose_again(tx)
        ):
            self._accept_both(tx, now)  # the other one accepted in the meantime
        return tx.result()

    def _may_tell(self, tx: _Tx, chooser: str) -> bool:
        """Whether the other partner may hear that ``chooser`` picked a mood (NOTIF-25, NOTIF-26).

        Never for a mood that always means no. And never to somebody who has a mood, because a
        message without a match would tell them that the two do not fit.
        """
        mood = tx.moods.get(chooser)
        definition = self.rules.get(mood.mood_id) if mood else None
        return (
            all(partner.choice_push for partner in self.partners.values())
            and definition is not None
            and not definition.blocks_all
            and chooser not in tx.pending
            and tx.moods.get(self.other(chooser)) is None
        )

    def _tell_choice(
        self, tx: _Tx, chooser: str, previous: ActiveMood | None, now: datetime
    ) -> None:
        """Invite the other partner once the choice counts, not again for a change of mood."""
        before = self.rules.get(previous.mood_id) if previous else None
        if (before is None or before.blocks_all) and self._may_tell(tx, chooser):
            tx.notify(self.other(chooser), NotificationType.PARTNER_CHOSE, now)

    def _stop_waiting(self, tx: _Tx, pending: PendingMood, now: datetime) -> None:
        """Evaluate now, unless the other partner is still within their own waiting time."""
        planned = tx.state.evaluate_at
        if planned is not None and planned > pending.until:
            return  # the other partner changed something later
        if tx.pending:
            tx.update(evaluate_at=max(item.until for item in tx.pending.values()))
        else:
            self._evaluate(tx, now)

    def clear_mood(self, state: CoupleState, partner_id: str, now: datetime) -> Result:
        """Clear a partner's mood actively."""
        self.partners[partner_id]
        tx = _Tx(self, state)
        tx.moods[partner_id] = None
        if partner_id in state.match_moods:
            tx.update(match_moods={**state.match_moods, partner_id: None})  # MATCH-18
        tx.update(change_cause=ChangeCause.ACTIVE, evaluate_at=now + self.debounce)
        if self.debounce <= timedelta(0):
            self._evaluate(tx, now)
        return tx.result()

    def extend(
        self, state: CoupleState, partner_id: str, now: datetime, duration: timedelta | None = None
    ) -> Result:
        """Add time to a partner's mood, up to 24 hours from now (LIFE-12)."""
        tx = _Tx(self, state)
        mood = tx.moods.get(partner_id)
        if mood is None:
            return tx.result()
        span = clamp_duration(duration or self.partners[partner_id].default_duration)
        extended = min(max(mood.expires_at, now) + span, now + MAX_DURATION)
        tx.moods[partner_id] = self._with_expiry(mood, max(mood.expires_at, extended), now)
        self._confirm(tx, partner_id, now)
        return tx.result()

    def change_duration(
        self,
        state: CoupleState,
        partner_id: str,
        now: datetime,
        *,
        duration: timedelta | None = None,
        until: datetime | None = None,
    ) -> Result:
        """Apply a newly chosen duration to the running mood, counted from now (LIFE-3).

        During a match the mood is never shortened (LIFE-18).
        """
        tx = _Tx(self, state)
        mood = tx.moods.get(partner_id)
        if mood is None:
            return tx.result()
        expires = until or now + clamp_duration(
            duration or self.partners[partner_id].default_duration
        )
        if state.outcome is Outcome.MATCH:
            expires = max(expires, mood.expires_at)
        tx.moods[partner_id] = self._with_expiry(mood, expires, now)
        self._confirm(tx, partner_id, now)
        return tx.result()

    def respond(
        self, state: CoupleState, partner_id: str, response: Response, now: datetime
    ) -> Result:
        """Accept or decline the current match (MATCH-9 … MATCH-14)."""
        tx = _Tx(self, state)
        if (
            state.outcome is not Outcome.MATCH
            or state.response_result is not Response.NONE
            or state.episode[partner_id].response is not Response.NONE
            or response is Response.NONE
            or state.chose_again(partner_id)
        ):
            return tx.result()  # MATCH-10, MATCH-14, MATCH-18
        tx.episode[partner_id] = replace(tx.episode[partner_id], response=response)
        other = self.other(partner_id)
        if response is Response.DECLINED:
            self._decline(tx, partner_id, other, now)
        elif tx.episode[other].response is Response.ACCEPTED and not state.chose_again(other):
            self._accept_both(tx, now)
        else:
            tx.notify(partner_id, NotificationType.ACCEPT_PENDING, now)  # NOTIF-19
        return tx.result()

    def withdraw(self, state: CoupleState, partner_id: str) -> Result:
        """Take back an acceptance while the other partner has not answered (MATCH-19)."""
        tx = _Tx(self, state)
        if can_withdraw(state, partner_id):
            tx.episode[partner_id] = replace(tx.episode[partner_id], response=Response.NONE)
            tx.remove(partner_id)  # "You're in" is no longer true
        return tx.result()

    def sanitize(self, state: CoupleState, now: datetime) -> Result:
        """Unset moods that no longer exist and re-evaluate silently (MOOD-6, SC-33)."""
        tx = _Tx(self, state)
        changed = False
        for partner_id, mood in state.moods.items():
            if mood is not None and self.rules.get(mood.mood_id) is None:
                tx.moods[partner_id] = None
                changed = True
        for partner_id, item in state.pending.items():
            if item.previous is not None and self.rules.get(item.previous.mood_id) is None:
                tx.pending[partner_id] = replace(item, previous=None)
        if changed:
            tx.update(change_cause=ChangeCause.SYSTEM)
            self._evaluate(tx, now)
        return tx.result()

    def send_summary(
        self, state: CoupleState, type_: NotificationType, now: datetime, data: Mapping[str, str]
    ) -> Result:
        """Send the statistics summary to both partners, held during quiet hours (STAT-14)."""
        tx = _Tx(self, state)
        for partner_id in self.partners:
            tx.notify(partner_id, type_, now, data=data)  # LIFE-14
        return tx.result()

    # --- time ------------------------------------------------------------------------------------

    def next_wakeup(self, state: CoupleState) -> datetime | None:
        """Return the earliest moment :meth:`tick` has something to do."""
        candidates: list[datetime] = []
        if state.evaluate_at:
            candidates.append(state.evaluate_at)
        for mood in state.moods.values():
            if mood is not None:
                candidates.append(mood.expires_at)
                if mood.remind_at:
                    candidates.append(mood.remind_at)
        for item in state.pending.values():
            candidates.append(item.until)
            if item.previous is not None:
                candidates.append(item.previous.expires_at)
        clear_at = self._clear_after_match_at(state)
        if clear_at:
            candidates.append(clear_at)
        if state.next_reset_at:
            candidates.append(state.next_reset_at)
        candidates.extend(h.release_at for held in state.held.values() for h in held)
        return min(candidates) if candidates else None

    def match_until(self, state: CoupleState) -> datetime | None:
        """Return when the match ends by itself: with the first of the two moods (LIFE-20).

        Once a partner chose again, the old value stays until the evaluation. Otherwise the other
        partner would see the change before it leads to an outcome (PRIV-11).
        """
        if state.outcome is not Outcome.MATCH:
            return None
        if any(state.chose_again(partner_id) for partner_id in self.partners):
            return state.match_until
        ends = [mood.expires_at for mood in state.moods.values() if mood is not None]
        ends += [at for at in (self._clear_after_match_at(state), state.next_reset_at) if at]
        return min(ends, default=None)

    def tick(self, state: CoupleState, now: datetime) -> Result:
        """Process everything that is due at ``now``."""
        tx = _Tx(self, state)
        settled: dict[str, ActiveMood | None] = {}
        for partner_id, item in state.pending.items():
            if item.until <= now:
                settled[partner_id] = tx.pending.pop(partner_id).previous
            elif item.previous is not None and item.previous.expires_at <= now:
                tx.pending[partner_id] = replace(item, previous=None)
        cause = self._expire_and_reset(tx, now)
        if cause is not None:
            if tx.state.evaluate_at is None:
                tx.update(change_cause=cause)
            self._evaluate(tx, now)
        elif tx.state.evaluate_at is not None and now >= tx.state.evaluate_at:
            self._evaluate(tx, now)
        for partner_id, previous in settled.items():
            self._tell_choice(tx, partner_id, previous, now)
        self._send_reminders(tx, now)
        self._release_held(tx, now)
        return tx.result()

    # --- internals -------------------------------------------------------------------------------

    def _set(
        self,
        tx: _Tx,
        partner_id: str,
        mood_id: str,
        now: datetime,
        *,
        duration: timedelta | None = None,
        until: datetime | None = None,
    ) -> None:
        partner = self.partners[partner_id]
        expires = until or now + clamp_duration(duration or partner.default_duration)
        mood = ActiveMood(mood_id, now, expires, self._remind_at(expires, now))
        self._activate(tx, partner_id, mood, now)

    def _activate(self, tx: _Tx, partner_id: str, mood: ActiveMood, now: datetime) -> None:
        if self.rules.get(mood.mood_id) is None:
            raise ValueError("unknown_mood")
        settled = replace(tx.state, moods=tx.moods, pending=tx.pending).settled_mood(partner_id)
        changed = settled is None or settled.mood_id != mood.mood_id
        if not changed:
            tx.pending.pop(partner_id, None)  # only the end changes, nothing to think about
        elif self.debounce > timedelta(0):
            tx.pending[partner_id] = PendingMood(now, now + self.debounce, settled)
        tx.moods[partner_id] = mood
        tx.update(change_cause=ChangeCause.ACTIVE, evaluate_at=now + self.debounce)
        self._confirm(tx, partner_id, now)
        if changed and self.debounce <= timedelta(0):
            self._tell_choice(tx, partner_id, settled, now)

    def _confirm(self, tx: _Tx, partner_id: str, now: datetime) -> None:
        mood = tx.moods[partner_id]
        if mood is None or not self.partners[partner_id].self_confirmation:
            return
        time_text = self.local(mood.expires_at).strftime("%H:%M")
        tx.notify(partner_id, NotificationType.SELF_CONFIRMATION, now, data={"time": time_text})

    def _clear_after_match_at(self, state: CoupleState) -> datetime | None:
        hold = self.settings.clear_after_match
        if hold is None or state.outcome is not Outcome.MATCH or state.match_started_at is None:
            return None
        return state.match_started_at + hold

    def _expire_and_reset(self, tx: _Tx, now: datetime) -> ChangeCause | None:
        cause: ChangeCause | None = None
        for partner_id, mood in tx.moods.items():
            if mood is not None and mood.expires_at <= now:
                tx.moods[partner_id] = None
                cause = ChangeCause.EXPIRED  # LIFE-5
        clear_at = self._clear_after_match_at(tx.state)
        if clear_at is not None and now >= clear_at:
            for partner_id in tx.moods:
                tx.moods[partner_id] = None
            cause = ChangeCause.CLEARED_AFTER_MATCH  # LIFE-8
        reset_at = tx.state.next_reset_at
        if reset_at is not None and now >= reset_at and self.settings.daily_reset_time:
            if any(m is not None for m in tx.moods.values()):
                cause = ChangeCause.RESET  # LIFE-7
            for partner_id in tx.moods:
                tx.moods[partner_id] = None
            tx.update(
                next_reset_at=next_occurrence(self.local(now), self.settings.daily_reset_time)
            )
        return cause

    def _evaluate(self, tx: _Tx, now: datetime) -> None:
        a, b = self.partners
        mood_a, mood_b = tx.moods.get(a), tx.moods.get(b)
        new = evaluate(
            mood_a.mood_id if mood_a else None, mood_b.mood_id if mood_b else None, self.rules
        )
        old = tx.state.outcome
        waiting = [item.until for item in tx.pending.values() if item.until > now]
        tx.update(evaluate_at=max(waiting, default=None))
        if new is old:
            if new is Outcome.MATCH and self._chose_again(tx):
                self._restart_match(tx, now)
            return
        tx.effects.append(FireEvent(EVENT_OUTCOME_CHANGED, {"from": old.value, "to": new.value}))
        cause = tx.state.change_cause
        if old is Outcome.MATCH:
            self._leave_match(tx, now, cause)
        if new is Outcome.MATCH:
            self._enter_match(tx, now)
        else:
            unsent = {NotificationType.MATCH, NotificationType.ACCEPT_PENDING}
            tx.held = {p: [h for h in held if h.type not in unsent] for p, held in tx.held.items()}
            tx.episode = {p: PartnerEpisode() for p in self.partners}
        tx.update(outcome=new, outcome_since=now)

    def _chose_again(self, tx: _Tx) -> bool:
        state = replace(tx.state, moods=tx.moods)
        return any(state.chose_again(partner_id) for partner_id in self.partners)

    def _restart_match(self, tx: _Tx, now: datetime) -> None:
        """Begin a new match, because a partner picked another mood that fits too (MATCH-18)."""
        tx.effects.append(MatchLogged("ended", now, _END_REASON[ChangeCause.ACTIVE]))
        tx.episode = {p: replace(e, response=Response.NONE) for p, e in tx.episode.items()}
        tx.held = {
            p: [h for h in held if h.type not in _OUTCOME_TYPES] for p, held in tx.held.items()
        }
        self._enter_match(tx, now)
        tx.update(outcome_since=now)

    def _enter_match(self, tx: _Tx, now: datetime) -> None:
        tx.update(
            match_started_at=now,
            response_result=Response.NONE,
            match_moods={p: m.mood_id for p, m in tx.moods.items() if m is not None},
        )
        self._protect(tx, now)
        tx.effects.append(MatchLogged("started", now))
        for partner_id in self.partners:
            tx.notify(partner_id, NotificationType.MATCH, now, (Action.ACCEPT, Action.DECLINE))

    def _leave_match(self, tx: _Tx, now: datetime, cause: ChangeCause) -> None:
        tx.effects.append(MatchLogged("ended", now, _END_REASON[cause]))
        if cause is ChangeCause.ACTIVE:
            for partner_id, episode in tx.episode.items():
                if episode.notified_match:
                    tx.notify(partner_id, NotificationType.MATCH_ENDED, now)
        elif cause is not ChangeCause.DECLINED:
            for partner_id in self.partners:
                tx.remove(partner_id)  # silent end (LIFE-19, NOTIF-21)
        tx.episode = {p: replace(e, response=Response.NONE) for p, e in tx.episode.items()}
        tx.update(match_started_at=None, response_result=Response.NONE, match_moods={})

    def _protect(self, tx: _Tx, anchor: datetime) -> None:
        for partner_id, mood in [(p, m) for p, m in tx.moods.items() if m is not None]:
            expires = protected_expiry(mood.expires_at, anchor, self.settings.match_hold)
            extended = mood.extended or expires > mood.expires_at
            tx.moods[partner_id] = replace(
                self._with_expiry(mood, expires, anchor), extended=extended
            )

    def _accept_both(self, tx: _Tx, now: datetime) -> None:
        tx.update(response_result=Response.ACCEPTED)
        tx.effects.append(MatchLogged("responded", now, Response.ACCEPTED.value))
        tx.effects.append(FireEvent(EVENT_MATCH_ACCEPTED))
        self._protect(tx, now)  # LIFE-18
        for partner_id in self.partners:
            tx.notify(partner_id, NotificationType.MATCH_ACCEPTED, now)

    def _decline(self, tx: _Tx, decliner: str, other: str, now: datetime) -> None:
        tx.update(response_result=Response.DECLINED)
        tx.effects.append(MatchLogged("responded", now, Response.DECLINED.value))
        tx.notify(other, NotificationType.MATCH_DECLINED, now)  # NOTIF-20
        tx.remove(decliner)
        tx.moods[decliner] = None  # MATCH-12
        tx.update(change_cause=ChangeCause.DECLINED)
        self._evaluate(tx, now)

    def _send_reminders(self, tx: _Tx, now: datetime) -> None:
        for partner_id, mood in tx.moods.items():
            if mood is None or mood.remind_at is None or now < mood.remind_at:
                continue
            tx.moods[partner_id] = replace(mood, remind_at=None)
            definition = self.rules.get(mood.mood_id)
            if definition is None or definition.blocks_all or tx.state.outcome is Outcome.MATCH:
                continue  # LIFE-11
            tx.notify(partner_id, NotificationType.EXPIRY_REMINDER, now, (Action.EXTEND,))

    def _still_valid(self, tx: _Tx, partner_id: str, type_: NotificationType) -> bool:
        state = tx.state
        open_match = state.outcome is Outcome.MATCH and state.response_result is Response.NONE
        if type_ is NotificationType.MATCH:
            return open_match and tx.episode[partner_id].response is Response.NONE
        if type_ is NotificationType.ACCEPT_PENDING:
            return open_match and tx.episode[partner_id].response is Response.ACCEPTED
        if type_ is NotificationType.PARTNER_CHOSE:
            return self._may_tell(tx, self.other(partner_id))
        if type_ in {NotificationType.EXPIRY_REMINDER, NotificationType.SELF_CONFIRMATION}:
            return tx.moods[partner_id] is not None
        return True  # accepted, declined, ended, summaries (LIFE-15)

    def _release_held(self, tx: _Tx, now: datetime) -> None:
        for partner_id, held in list(tx.held.items()):
            if not held or now < min(h.release_at for h in held):
                continue
            windows = self.partners[partner_id].quiet_hours
            until = quiet_until(self.local(now), windows) if windows else None
            if until is not None:  # still quiet (e.g. changed configuration)
                tx.held[partner_id] = [replace(h, release_at=until) for h in held]
                continue
            tx.held[partner_id] = []
            valid = [h for h in held if self._still_valid(tx, partner_id, h.type)]
            if valid:
                best = min(valid, key=lambda h: _PRIORITY.index(h.type))
                tx.deliver(partner_id, best.type, best.actions, best.data)


def can_withdraw(state: CoupleState, partner_id: str) -> bool:
    """Whether the partner accepted and the other one has not answered yet (MATCH-19)."""
    return (
        state.outcome is Outcome.MATCH
        and state.response_result is Response.NONE
        and state.episode[partner_id].response is Response.ACCEPTED
        and not state.chose_again(partner_id)
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _mood_to_dict(mood: ActiveMood) -> dict[str, str | bool | None]:
    return {
        "mood_id": mood.mood_id,
        "set_at": mood.set_at.isoformat(),
        "expires_at": mood.expires_at.isoformat(),
        "remind_at": _iso(mood.remind_at),
        "extended": mood.extended,
    }


def _mood_from_dict(data: Mapping[str, Any]) -> ActiveMood:
    return ActiveMood(
        mood_id=data["mood_id"],
        set_at=datetime.fromisoformat(data["set_at"]),
        expires_at=datetime.fromisoformat(data["expires_at"]),
        remind_at=_dt(data.get("remind_at")),
        extended=data.get("extended", False),
    )
