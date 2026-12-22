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
    NotificationType.NUDGE,
    NotificationType.MATCH_ENDED,
    NotificationType.EXPIRY_REMINDER,
    NotificationType.SELF_CONFIRMATION,
    NotificationType.SUMMARY_MONTHLY,
    NotificationType.SUMMARY_WEEKLY,
)

_OUTCOME_TYPES = frozenset(
    {
        NotificationType.NUDGE,
        NotificationType.ACCEPT_PENDING,
        NotificationType.MATCH,
        NotificationType.MATCH_ACCEPTED,
        NotificationType.MATCH_DECLINED,
        NotificationType.MATCH_ENDED,
    }
)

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
    # Partners the current nudge is for, and whether *I'm in* works for them (NOTIF-17, PRIV-12).
    nudged: Mapping[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible data."""
        return {
            "moods": {p: None if m is None else _mood_to_dict(m) for p, m in self.moods.items()},
            "episode": {
                p: {
                    "notified_nudge": e.notified_nudge,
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
            "nudged": dict(self.nudged),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CoupleState:
        """Deserialize data produced by :meth:`to_dict`."""
        return cls(
            moods={p: None if m is None else _mood_from_dict(m) for p, m in data["moods"].items()},
            episode={
                p: PartnerEpisode(
                    notified_nudge=e["notified_nudge"],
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
                )
                for p, held in data["held"].items()
            },
            outcome=Outcome(data["outcome"]),
            outcome_since=_dt(data["outcome_since"]),
            match_started_at=_dt(data["match_started_at"]),
            response_result=Response(data["response_result"]),
            change_cause=ChangeCause(data["change_cause"]),
            evaluate_at=_dt(data["evaluate_at"]),
            next_reset_at=_dt(data["next_reset_at"]),
            nudged=dict(data.get("nudged", {})),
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
        self.nudged = dict(state.nudged)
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
            nudged=self.nudged,
        )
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
        if type_ is NotificationType.NUDGE:
            self.episode[partner_id] = replace(episode, notified_nudge=True)
        elif type_ is NotificationType.MATCH:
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
        return replace(mood, expires_at=expires_at, remind_at=self._remind_at(expires_at, now))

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
    ) -> Result:
        """Set a partner's mood (LIFE-2, LIFE-4). Evaluation follows after debounce (LIFE-9)."""
        tx = _Tx(self, state)
        self._set(tx, partner_id, mood_id, now, duration=duration, until=until)
        if self.debounce <= timedelta(0):
            self._evaluate(tx, now)
        return tx.result()

    def clear_mood(self, state: CoupleState, partner_id: str, now: datetime) -> Result:
        """Clear a partner's mood actively."""
        self.partners[partner_id]
        tx = _Tx(self, state)
        tx.moods[partner_id] = None
        tx.nudged.pop(partner_id, None)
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
        ):
            return tx.result()  # MATCH-10, MATCH-14
        tx.episode[partner_id] = replace(tx.episode[partner_id], response=response)
        other = self.other(partner_id)
        if response is Response.DECLINED:
            self._decline(tx, partner_id, other, now)
        elif tx.episode[other].response is Response.ACCEPTED:
            self._accept_both(tx, now)
        else:
            tx.notify(partner_id, NotificationType.ACCEPT_PENDING, now)  # NOTIF-19
        return tx.result()

    def im_in(self, state: CoupleState, partner_id: str, now: datetime) -> Result:
        """Upgrade an undecided partner to a keen mood; never shortens it (NOTIF-18)."""
        tx = _Tx(self, state)
        other_mood = state.moods.get(self.other(partner_id))
        own_mood = state.moods.get(partner_id)
        if state.outcome is not Outcome.NUDGE or other_mood is None or own_mood is None:
            return tx.result()
        if self.rules.is_lower(other_mood.mood_id, own_mood.mood_id):
            return tx.result()  # only the undecided side may use it
        target = self.rules.upgrade_target(own_mood.mood_id, other_mood.mood_id)
        if target is None:
            return tx.result()
        until = max(own_mood.expires_at, now + self.partners[partner_id].default_duration)
        self._set(tx, partner_id, target, now, until=until)
        self._evaluate(tx, now)
        return tx.result()

    def sanitize(self, state: CoupleState, now: datetime) -> Result:
        """Unset moods that no longer exist and re-evaluate silently (MOOD-6, SC-33)."""
        tx = _Tx(self, state)
        changed = False
        for partner_id, mood in state.moods.items():
            if mood is not None and self.rules.get(mood.mood_id) is None:
                tx.moods[partner_id] = None
                changed = True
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
        clear_at = self._clear_after_match_at(state)
        if clear_at:
            candidates.append(clear_at)
        if state.next_reset_at:
            candidates.append(state.next_reset_at)
        candidates.extend(h.release_at for held in state.held.values() for h in held)
        return min(candidates) if candidates else None

    def tick(self, state: CoupleState, now: datetime) -> Result:
        """Process everything that is due at ``now``."""
        tx = _Tx(self, state)
        cause = self._expire_and_reset(tx, now)
        if cause is not None:
            if tx.state.evaluate_at is None:
                tx.update(change_cause=cause)
            self._evaluate(tx, now)
        elif tx.state.evaluate_at is not None and now >= tx.state.evaluate_at:
            self._evaluate(tx, now)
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
        if self.rules.get(mood_id) is None:
            raise ValueError("unknown_mood")
        expires = until or now + clamp_duration(duration or partner.default_duration)
        tx.nudged.pop(partner_id, None)  # it was for the previous mood
        tx.moods[partner_id] = ActiveMood(mood_id, now, expires, self._remind_at(expires, now))
        tx.update(change_cause=ChangeCause.ACTIVE, evaluate_at=now + self.debounce)
        self._confirm(tx, partner_id, now)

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
        tx.update(evaluate_at=None)
        tx.nudged = self._nudged(mood_a, mood_b) if new is Outcome.NUDGE else {}
        if new is old:
            if new is Outcome.NUDGE:
                self._enter_nudge(tx, now)  # a partner may have become undecided (NOTIF-17)
            return
        tx.effects.append(FireEvent(EVENT_OUTCOME_CHANGED, {"from": old.value, "to": new.value}))
        cause = tx.state.change_cause
        if old is Outcome.NUDGE:  # STAT-7 hooks
            reason = "match" if new is Outcome.MATCH else _END_REASON[cause]
            tx.effects.append(MatchLogged("nudge_ended", now, reason))
        if new is Outcome.NUDGE:
            tx.effects.append(MatchLogged("nudge_started", now))
        if old is Outcome.MATCH:
            self._leave_match(tx, now, cause)
        if new is Outcome.MATCH:
            self._enter_match(tx, now)
        elif new is Outcome.NUDGE and old is Outcome.NONE:
            self._enter_nudge(tx, now)
        elif new is Outcome.NONE and old is Outcome.NUDGE:
            for partner_id, episode in tx.episode.items():
                if episode.notified_nudge:
                    tx.remove(partner_id)
        if new is Outcome.NONE:
            tx.held = {
                p: [
                    h
                    for h in held
                    if h.type
                    not in {
                        NotificationType.NUDGE,
                        NotificationType.MATCH,
                        NotificationType.ACCEPT_PENDING,
                    }
                ]
                for p, held in tx.held.items()
            }
            tx.episode = {p: PartnerEpisode() for p in self.partners}
        tx.update(outcome=new, outcome_since=now)

    def _nudged(self, mood_a: ActiveMood | None, mood_b: ActiveMood | None) -> dict[str, bool]:
        """Return the undecided partners, with whether *I'm in* leads anywhere (NOTIF-17)."""
        assert mood_a is not None  # noqa: S101 - a nudge outcome implies both moods are set
        assert mood_b is not None  # noqa: S101
        a, b = self.partners
        return {
            partner_id: self.rules.upgrade_target(own.mood_id, other.mood_id) is not None
            for partner_id, own, other in ((a, mood_a, mood_b), (b, mood_b, mood_a))
            if not self.rules.is_lower(other.mood_id, own.mood_id)
        }

    def _enter_nudge(self, tx: _Tx, now: datetime) -> None:
        if not self.settings.nudge_notifications:
            return
        for partner_id, can_upgrade in tx.nudged.items():  # the keen partner gets nothing
            episode = tx.episode[partner_id]
            held = any(n.type is NotificationType.NUDGE for n in tx.held[partner_id])
            if episode.notified_nudge or episode.notified_match or held:
                continue  # at most once per episode (NOTIF-4)
            actions = (Action.IM_IN,) if can_upgrade else ()
            tx.notify(partner_id, NotificationType.NUDGE, now, actions)

    def _enter_match(self, tx: _Tx, now: datetime) -> None:
        tx.update(match_started_at=now, response_result=Response.NONE)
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
        tx.update(match_started_at=None, response_result=Response.NONE)

    def _protect(self, tx: _Tx, anchor: datetime) -> None:
        hold = self.settings.match_hold
        tx.moods.update(
            {
                partner_id: self._with_expiry(
                    mood, protected_expiry(mood.expires_at, anchor, hold), anchor
                )
                for partner_id, mood in tx.moods.items()
                if mood is not None
            }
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
        if type_ is NotificationType.NUDGE:
            return state.outcome is Outcome.NUDGE
        if type_ is NotificationType.MATCH:
            return open_match and tx.episode[partner_id].response is Response.NONE
        if type_ is NotificationType.ACCEPT_PENDING:
            return open_match and tx.episode[partner_id].response is Response.ACCEPTED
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


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _mood_to_dict(mood: ActiveMood) -> dict[str, str | None]:
    return {
        "mood_id": mood.mood_id,
        "set_at": mood.set_at.isoformat(),
        "expires_at": mood.expires_at.isoformat(),
        "remind_at": _iso(mood.remind_at),
    }


def _mood_from_dict(data: Mapping[str, Any]) -> ActiveMood:
    return ActiveMood(
        mood_id=data["mood_id"],
        set_at=datetime.fromisoformat(data["set_at"]),
        expires_at=datetime.fromisoformat(data["expires_at"]),
        remind_at=_dt(data.get("remind_at")),
    )
