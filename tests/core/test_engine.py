"""Engine tests derived from the acceptance scenarios (docs/acceptance-scenarios.md)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.frisky.core.engine import CoupleState, Engine, Result
from custom_components.frisky.core.models import (
    Action,
    ChangeCause,
    CoupleSettings,
    Effect,
    FireEvent,
    MatchLogged,
    NotificationType as T,
    Notify,
    Outcome,
    PartnerSettings,
    QuietWindow,
    RemoveNotification,
    Response,
)
from custom_components.frisky.core.rules import RuleSet

from .conftest import A, B

TZ = ZoneInfo("Europe/Berlin")
DEBOUNCE = timedelta(seconds=60)


def t(hour: int, minute: int = 0, second: int = 0, day: int = 21) -> datetime:
    """Local Berlin time on 2026-12-<day> (21 = Monday)."""
    return datetime(2026, 12, day, hour, minute, second, tzinfo=TZ)


def notes(effects: list[Effect]) -> list[tuple[str, T]]:
    return [(e.partner_id, e.type) for e in effects if isinstance(e, Notify)]


def removed(effects: list[Effect]) -> list[str]:
    return [e.partner_id for e in effects if isinstance(e, RemoveNotification)]


class Harness:
    """Drives the engine like the Home Assistant adapter does (apply command, then tick)."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self.state = engine.initial_state(t(0, 0))
        self.effects: list[Effect] = []

    def _take(self, result: Result) -> list[Effect]:
        self.state = result.state
        self.effects.extend(result.effects)
        return list(result.effects)

    def set(
        self, partner: str, mood: str, now: datetime, duration: timedelta | None = None
    ) -> list[Effect]:
        return self._take(self.engine.set_mood(self.state, partner, mood, now, duration=duration))

    def clear(self, partner: str, now: datetime) -> list[Effect]:
        return self._take(self.engine.clear_mood(self.state, partner, now))

    def respond(self, partner: str, response: Response, now: datetime) -> list[Effect]:
        return self._take(self.engine.respond(self.state, partner, response, now))

    def im_in(self, partner: str, now: datetime) -> list[Effect]:
        return self._take(self.engine.im_in(self.state, partner, now))

    def extend(self, partner: str, now: datetime) -> list[Effect]:
        return self._take(self.engine.extend(self.state, partner, now))

    def tick(self, now: datetime) -> list[Effect]:
        return self._take(self.engine.tick(self.state, now))

    def run_until(self, end: datetime) -> list[Effect]:
        """Tick at every wake-up until ``end`` (inclusive), like the adapter's timer."""
        collected: list[Effect] = []
        for _ in range(500):
            wake = self.engine.next_wakeup(self.state)
            if wake is None or wake > end:
                break
            collected += self.tick(wake)
        return collected


def make_engine(
    rules: RuleSet,
    partners: dict[str, PartnerSettings],
    **couple: object,
) -> Engine:
    settings = CoupleSettings(**couple)  # type: ignore[arg-type]
    return Engine(partners=partners, rules=rules, settings=settings, tz=TZ, debounce=DEBOUNCE)


@pytest.fixture
def h(rules: RuleSet, partners: dict[str, PartnerSettings]) -> Harness:
    return Harness(make_engine(rules, partners))


# --- Matching and notifications ------------------------------------------------------------


def test_sc_01_time_shifted_match(h: Harness) -> None:
    h.set(A, "yes_please", t(18))
    h.set(B, "surprise_me", t(20, 30))
    assert h.state.outcome is Outcome.NONE  # debounce pending
    effects = h.run_until(t(20, 31))
    assert sorted(notes(effects)) == [(A, T.MATCH), (B, T.MATCH)]
    match = next(e for e in effects if isinstance(e, Notify))
    assert match.actions == (Action.ACCEPT, Action.DECLINE)
    assert h.state.outcome is Outcome.MATCH


def test_sc_02_mood_expired_before_partner_reacted(h: Harness) -> None:
    h.set(A, "yes_please", t(17))
    reminders = h.run_until(t(21, 29))
    assert notes(reminders) == [(A, T.EXPIRY_REMINDER)]
    reminder = next(e for e in reminders if isinstance(e, Notify))
    assert reminder.actions == (Action.EXTEND,)
    h.set(B, "yes_please", t(21, 30))
    assert notes(h.run_until(t(22))) == []
    assert h.state.outcome is Outcome.NONE


def test_sc_03_extend_from_reminder(h: Harness) -> None:
    h.set(A, "yes_please", t(17))
    h.run_until(t(20, 30))
    h.extend(A, t(20, 35))
    mood = h.state.moods[A]
    assert mood is not None
    assert mood.expires_at == t(1, day=22)  # LIFE-12: added to 21:00, not to now
    h.set(B, "yes_please", t(21, 30))
    assert sorted(notes(h.run_until(t(21, 32)))) == [(A, T.MATCH), (B, T.MATCH)]


def test_sc_04_blocking_overrides(h: Harness) -> None:
    h.set(A, "yes_please", t(19))
    h.set(B, "not_tonight", t(19, 1))
    assert notes(h.run_until(t(19, 5))) == []
    assert h.state.outcome is Outcome.NONE


def test_sc_05_nudge_then_upgrade(h: Harness) -> None:
    h.set(A, "maybe", t(19))
    h.set(B, "yes_please", t(19))
    assert notes(h.run_until(t(19, 2))) == [(A, T.NUDGE)]  # NOTIF-17: only the undecided
    nudge = next(e for e in h.effects if isinstance(e, Notify) and e.type is T.NUDGE)
    assert nudge.actions == (Action.IM_IN,)
    h.set(A, "yes_please", t(19, 10))
    assert sorted(notes(h.run_until(t(19, 12)))) == [(A, T.MATCH), (B, T.MATCH)]


def test_sc_06_match_ends_by_active_change(h: Harness) -> None:
    h.set(A, "yes_please", t(19))
    h.set(B, "yes_please", t(19))
    h.run_until(t(19, 2))
    h.set(B, "not_tonight", t(19, 30))
    assert sorted(notes(h.run_until(t(19, 32)))) == [(A, T.MATCH_ENDED), (B, T.MATCH_ENDED)]


def test_sc_07_nudge_ends_silently(h: Harness) -> None:
    h.set(A, "maybe", t(19))
    h.set(B, "yes_please", t(19))
    h.run_until(t(19, 2))
    h.clear(A, t(19, 10))
    effects = h.run_until(t(19, 12))
    assert notes(effects) == []
    assert removed(effects) == [A]
    assert h.state.outcome is Outcome.NONE


def test_sc_08_rapid_changes_are_debounced(h: Harness) -> None:
    h.set(A, "yes_please", t(19))
    h.run_until(t(19, 2))
    h.set(B, "surprise_me", t(20, 0, 0))
    h.set(B, "not_tonight", t(20, 0, 20))
    h.set(B, "yes_please", t(20, 0, 40))
    assert notes(h.run_until(t(20, 1, 30))) == []  # timer restarted at 20:00:40
    effects = h.run_until(t(20, 2))
    assert sorted(notes(effects)) == [(A, T.MATCH), (B, T.MATCH)]


def test_sc_09_clear_after_match(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    h = Harness(make_engine(rules, partners, clear_after_match=timedelta(hours=1)))
    h.set(A, "yes_please", t(20, 59))
    h.set(B, "yes_please", t(20, 59))
    h.run_until(t(21, 0))
    effects = h.run_until(t(22, 0))
    assert notes(effects) == []
    assert sorted(removed(effects)) == [A, B]
    assert h.state.moods[A] is None
    assert h.state.moods[B] is None


def test_sc_13_clear_after_match_cancelled(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    h = Harness(make_engine(rules, partners, clear_after_match=timedelta(hours=1)))
    h.set(A, "yes_please", t(20, 59))
    h.set(B, "yes_please", t(20, 59))
    h.run_until(t(21, 0))
    h.set(B, "not_tonight", t(21, 20))
    assert sorted(notes(h.run_until(t(21, 22)))) == [(A, T.MATCH_ENDED), (B, T.MATCH_ENDED)]
    h.run_until(t(22, 1))
    assert h.state.moods[A] is not None  # not cleared at 22:00


def test_events_on_outcome_change(h: Harness) -> None:  # NOTIF-14
    h.set(A, "yes_please", t(19))
    h.set(B, "yes_please", t(19))
    effects = h.run_until(t(19, 2))
    assert FireEvent("outcome_changed", {"from": "none", "to": "match"}) in effects


# --- Quiet hours -----------------------------------------------------------------------------


@pytest.fixture
def work_quiet(rules: RuleSet, partners: dict[str, PartnerSettings]) -> Harness:
    work = QuietWindow(time(8), time(17), frozenset(range(5)))
    partners = {**partners, B: replace(partners[B], quiet_hours=(work,))}
    return Harness(make_engine(rules, partners))


def test_sc_10_held_during_work(work_quiet: Harness) -> None:
    h = work_quiet
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.set(B, "surprise_me", t(12, 10), duration=timedelta(hours=8))
    assert notes(h.run_until(t(12, 11))) == [(A, T.MATCH)]
    assert notes(h.run_until(t(17))) == [(B, T.MATCH)]
    assert h.state.episode[B].notified_match


def test_sc_11_held_notification_becomes_invalid(work_quiet: Harness) -> None:
    h = work_quiet
    h.set(A, "yes_please", t(12), duration=timedelta(hours=4))
    h.set(B, "surprise_me", t(12, 10))
    h.run_until(t(12, 11))
    effects = h.run_until(t(17, 30))
    assert (B, T.MATCH) not in notes(effects)
    assert (B, T.MATCH_ENDED) not in notes(effects)
    assert (A, T.MATCH_ENDED) not in notes(effects)  # silent end by expiry (LIFE-19)


def test_sc_12_night(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    night = QuietWindow(time(23), time(7))
    partners = {**partners, B: replace(partners[B], quiet_hours=(night,))}
    h = Harness(make_engine(rules, partners))
    h.set(B, "maybe", t(0, 50, day=22))
    h.set(A, "yes_please", t(1, day=22))
    assert notes(h.run_until(t(1, 2, day=22))) == []  # A is keen: nothing; B held
    later = notes(h.run_until(t(7, 1, day=22)))
    assert (B, T.NUDGE) not in later  # A's mood expired at 05:00


def test_held_notifications_collapse(work_quiet: Harness) -> None:  # LIFE-16
    h = work_quiet
    h.set(B, "maybe", t(12), duration=timedelta(hours=8))
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 2))  # nudge held for B
    h.set(B, "yes_please", t(12, 30), duration=timedelta(hours=8))
    h.run_until(t(12, 32))  # match held for B
    assert notes(h.run_until(t(17))) == [(B, T.MATCH)]


def test_summary_held_during_quiet_hours(work_quiet: Harness) -> None:  # STAT-14, LIFE-14
    h = work_quiet
    effects = h._take(h.engine.send_summary(h.state, T.SUMMARY_WEEKLY, t(10), {"count": "6"}))
    assert notes(effects) == [(A, T.SUMMARY_WEEKLY)]  # A has no quiet hours
    released = [e for e in h.run_until(t(17)) if isinstance(e, Notify)]
    assert [(e.partner_id, e.type, e.data) for e in released] == [
        (B, T.SUMMARY_WEEKLY, {"count": "6"})
    ]


def test_summary_yields_to_held_outcome(work_quiet: Harness) -> None:  # LIFE-16
    h = work_quiet
    h.set(A, "yes_please", t(9), duration=timedelta(hours=10))
    h.set(B, "surprise_me", t(9), duration=timedelta(hours=10))
    h.run_until(t(9, 2))  # match held for B
    h._take(h.engine.send_summary(h.state, T.SUMMARY_MONTHLY, t(10), {"count": "3"}))
    assert notes(h.run_until(t(17))) == [(B, T.MATCH)]


# --- Responses and match duration -------------------------------------------------------------


@pytest.fixture
def matched(h: Harness) -> Harness:
    h.set(A, "yes_please", t(20))
    h.set(B, "yes_please", t(20))
    h.run_until(t(20, 1))
    assert h.state.outcome is Outcome.MATCH
    return h


def test_sc_50_both_accept(matched: Harness) -> None:
    h = matched
    assert notes(h.respond(A, Response.ACCEPTED, t(20, 5))) == [(A, T.ACCEPT_PENDING)]
    effects = h.respond(B, Response.ACCEPTED, t(20, 12))
    assert sorted(notes(effects)) == [(A, T.MATCH_ACCEPTED), (B, T.MATCH_ACCEPTED)]
    assert FireEvent("match_accepted") in effects
    assert h.state.response_result is Response.ACCEPTED
    for partner in (A, B):
        mood = h.state.moods[partner]
        assert mood is not None
        assert mood.expires_at >= t(22, 12)


def test_sc_51_one_declines(matched: Harness) -> None:
    h = matched
    h.respond(A, Response.ACCEPTED, t(20, 5))
    effects = h.respond(B, Response.DECLINED, t(20, 6))
    assert notes(effects) == [(A, T.MATCH_DECLINED)]
    assert removed(effects) == [B]
    assert h.state.moods[B] is None
    assert h.state.outcome is Outcome.NONE


def test_sc_52_both_decline(matched: Harness) -> None:
    h = matched
    assert notes(h.respond(A, Response.DECLINED, t(20, 5))) == [(B, T.MATCH_DECLINED)]
    assert h.respond(B, Response.DECLINED, t(20, 6)) == []


def test_sc_53_no_response(matched: Harness) -> None:
    h = matched
    effects = h.run_until(t(0, 1, day=22))
    assert notes(effects) == []
    assert sorted(removed(effects)) == [A, B]


def test_sc_54_late_tap(matched: Harness) -> None:
    h = matched
    h.run_until(t(0, 1, day=22))
    assert h.respond(A, Response.ACCEPTED, t(0, 2, day=22)) == []


def test_response_is_final(matched: Harness) -> None:  # MATCH-10
    h = matched
    h.respond(A, Response.ACCEPTED, t(20, 5))
    assert h.respond(A, Response.DECLINED, t(20, 6)) == []


def test_sc_55_match_protection(h: Harness) -> None:
    h.set(A, "yes_please", t(18))
    h.set(B, "yes_please", t(20))
    h.run_until(t(20, 1))
    mood_a, mood_b = h.state.moods[A], h.state.moods[B]
    assert mood_a is not None
    assert mood_b is not None
    assert mood_a.expires_at == t(22, 1)
    assert mood_b.expires_at == t(0, 0, day=22)
    effects = h.run_until(t(22, 2))
    assert notes(effects) == []
    assert h.state.outcome is Outcome.NONE


def test_sc_56_per_partner_duration(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    partners = {**partners, B: replace(partners[B], default_duration=timedelta(hours=6))}
    h = Harness(make_engine(rules, partners))
    h.set(A, "maybe", t(19))
    h.set(B, "maybe", t(19))
    assert h.state.moods[A] is not None
    assert h.state.moods[B] is not None
    assert h.state.moods[A].expires_at == t(23)  # type: ignore[union-attr]
    assert h.state.moods[B].expires_at == t(1, day=22)  # type: ignore[union-attr]


def test_sc_58_im_in(h: Harness) -> None:
    h.set(A, "yes_please", t(18))
    h.set(B, "maybe", t(20, 30))
    h.run_until(t(20, 31))
    effects = h.im_in(B, t(20, 45))
    assert sorted(notes(effects)) == [(A, T.MATCH), (B, T.MATCH)]  # immediate, no debounce
    mood = h.state.moods[B]
    assert mood is not None
    assert mood.mood_id == "yes_please"


def test_im_in_without_nudge_is_ignored(h: Harness) -> None:
    h.set(B, "maybe", t(20))
    assert h.im_in(B, t(20, 5)) == []


def test_sc_59_nudge_notifications_disabled(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    h = Harness(make_engine(rules, partners, nudge_notifications=False))
    h.set(A, "yes_please", t(19))
    h.set(B, "maybe", t(19))
    assert notes(h.run_until(t(19, 2))) == []
    assert h.state.outcome is Outcome.NUDGE


def test_sc_27_self_confirmation(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    partners = {**partners, A: replace(partners[A], self_confirmation=True)}
    h = Harness(make_engine(rules, partners))
    effects = h.set(A, "yes_please", t(19))
    assert notes(effects) == [(A, T.SELF_CONFIRMATION)]
    confirmation = next(e for e in effects if isinstance(e, Notify))
    assert confirmation.data == {"time": "23:00"}


# --- Statistics hooks, reset, restart ---------------------------------------------------------


def test_statistics_hooks(matched: Harness) -> None:
    h = matched
    assert MatchLogged("started", t(20, 1)) in h.effects
    h.respond(A, Response.DECLINED, t(20, 5))
    assert MatchLogged("responded", t(20, 5), "declined") in h.effects
    assert MatchLogged("ended", t(20, 5), "declined") in h.effects


def test_daily_reset(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:  # LIFE-7
    h = Harness(make_engine(rules, partners, daily_reset_time=time(6)))
    h.set(A, "yes_please", t(5), duration=timedelta(hours=8))
    h.set(B, "yes_please", t(5), duration=timedelta(hours=8))
    h.run_until(t(5, 1))
    effects = h.run_until(t(6))
    assert h.state.moods[A] is None
    assert notes(effects) == []  # silent end (LIFE-19)


def test_sc_31_expired_during_downtime(h: Harness) -> None:
    h.set(A, "yes_please", t(19, 59), duration=timedelta(hours=2))
    h.set(B, "yes_please", t(19, 59), duration=timedelta(hours=8))
    h.run_until(t(20, 0))
    effects = h.tick(t(22, 30))  # HA was down, first tick after restart
    assert notes(effects) == []
    assert h.state.outcome is Outcome.NONE


def test_sanitize_drops_deleted_moods(h: Harness, partners: dict[str, PartnerSettings]) -> None:
    h.set(A, "surprise_me", t(19))  # SC-33
    narrowed = RuleSet.from_moods(m for m in h.engine.rules.moods if m.mood_id != "surprise_me")
    engine = Engine(
        partners=partners, rules=narrowed, settings=CoupleSettings(), tz=TZ, debounce=DEBOUNCE
    )
    result = engine.sanitize(h.state, t(19, 5))
    assert result.state.moods[A] is None
    assert [e for e in result.effects if isinstance(e, Notify)] == []


def test_unknown_partner_is_rejected(h: Harness) -> None:
    with pytest.raises(KeyError):
        h.set("stranger", "maybe", t(19))


def test_unknown_mood_is_rejected(h: Harness) -> None:
    with pytest.raises(ValueError, match="unknown_mood"):
        h.set(A, "nope", t(19))


def test_state_roundtrip(matched: Harness) -> None:  # STORE-1
    data = matched.state.to_dict()
    assert CoupleState.from_dict(data) == matched.state


def test_change_cause_is_recorded(h: Harness) -> None:
    h.set(A, "maybe", t(19))
    assert h.state.change_cause is ChangeCause.ACTIVE


# --- Edge cases (branch coverage of the core, CS-19) -----------------------------------------


def test_exactly_two_partners_required(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    with pytest.raises(ValueError, match="partner_count"):
        Engine(partners={A: partners[A]}, rules=rules, settings=CoupleSettings(), tz=TZ)


def test_no_reminder_for_short_moods(h: Harness) -> None:  # LIFE-11
    h.set(A, "yes_please", t(19), duration=timedelta(minutes=20))
    mood = h.state.moods[A]
    assert mood is not None
    assert mood.remind_at is None


def test_reminders_can_be_disabled(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    h = Harness(make_engine(rules, partners, expiry_reminder=timedelta(0)))
    h.set(A, "yes_please", t(19))
    assert h.state.moods[A].remind_at is None  # type: ignore[union-attr]


def test_no_reminder_for_blocking_mood(h: Harness) -> None:
    h.set(A, "not_tonight", t(19))
    assert notes(h.run_until(t(23, 1))) == []


def test_without_debounce_evaluation_is_immediate(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    engine = Engine(
        partners=partners, rules=rules, settings=CoupleSettings(), tz=TZ, debounce=timedelta(0)
    )
    h = Harness(engine)
    h.set(A, "yes_please", t(19))
    assert sorted(notes(h.set(B, "yes_please", t(19)))) == [(A, T.MATCH), (B, T.MATCH)]
    assert sorted(notes(h.clear(B, t(19, 5)))) == [(A, T.MATCH_ENDED), (B, T.MATCH_ENDED)]


def test_extend_without_mood_does_nothing(h: Harness) -> None:
    assert h.extend(A, t(19)) == []
    assert h.state.moods[A] is None


def test_respond_without_match_is_ignored(h: Harness) -> None:
    assert h.respond(A, Response.ACCEPTED, t(19)) == []


def test_respond_none_is_ignored(matched: Harness) -> None:
    assert matched.respond(A, Response.NONE, t(20, 5)) == []


def test_im_in_by_keen_partner_is_ignored(h: Harness) -> None:
    h.set(A, "yes_please", t(19))
    h.set(B, "maybe", t(19))
    h.run_until(t(19, 2))
    assert h.im_in(A, t(19, 5)) == []


def test_im_in_without_matching_target(partners: dict[str, PartnerSettings]) -> None:
    from custom_components.frisky.core.models import Mood  # noqa: PLC0415

    rules = RuleSet.from_moods(
        (Mood("low", "Low", 0, nudge_with=frozenset({"high"})), Mood("high", "High", 1))
    )
    h = Harness(make_engine(rules, partners))
    h.set(A, "low", t(19))
    h.set(B, "high", t(19))
    effects = h.run_until(t(19, 2))
    nudge = next(e for e in effects if isinstance(e, Notify))
    assert nudge.actions == ()
    assert h.im_in(A, t(19, 5)) == []


def test_sanitize_without_changes(h: Harness) -> None:
    h.set(A, "maybe", t(19))
    assert h.engine.sanitize(h.state, t(19, 1)).state == h.state


def test_expiry_during_pending_change_keeps_active_cause(h: Harness) -> None:
    h.set(A, "yes_please", t(19), duration=timedelta(minutes=30))
    h.set(B, "yes_please", t(19))
    h.run_until(t(19, 1))
    h.set(
        B, "surprise_me", t(21, 0, 30)
    )  # A's mood (protected until 21:01) expires during debounce
    effects = h.tick(t(21, 1))
    assert sorted(notes(effects)) == [(A, T.MATCH_ENDED), (B, T.MATCH_ENDED)]


def test_daily_reset_without_moods(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    h = Harness(make_engine(rules, partners, daily_reset_time=time(6)))
    assert h.run_until(t(6)) == []
    assert h.state.next_reset_at == t(6, day=22)


def test_match_ended_only_to_notified_partner(work_quiet: Harness) -> None:  # NOTIF-6
    h = work_quiet
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.set(B, "yes_please", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 1))
    h.set(A, "not_tonight", t(13))
    assert notes(h.run_until(t(13, 2))) == [(A, T.MATCH_ENDED)]
    assert notes(h.run_until(t(17))) == []  # B's held match is no longer valid


def test_held_accept_pending_is_released(work_quiet: Harness) -> None:
    h = work_quiet
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.set(B, "yes_please", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 1))
    h.respond(B, Response.ACCEPTED, t(12, 5))  # B accepts on the dashboard during work hours
    assert notes(h.run_until(t(17))) == [(B, T.ACCEPT_PENDING)]


def test_held_decline_is_released(work_quiet: Harness) -> None:
    h = work_quiet
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.set(B, "yes_please", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 1))
    h.respond(A, Response.DECLINED, t(12, 5))
    assert notes(h.run_until(t(17))) == [(B, T.MATCH_DECLINED)]


def test_held_notification_waits_if_still_quiet(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    short = QuietWindow(time(12), time(13))
    long = QuietWindow(time(12), time(18))
    quiet = {**partners, B: replace(partners[B], quiet_hours=(short,))}
    h = Harness(make_engine(rules, quiet))
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.set(B, "yes_please", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 1))
    h.engine = make_engine(rules, {**partners, B: replace(partners[B], quiet_hours=(long,))})
    assert notes(h.run_until(t(13))) == []
    assert notes(h.run_until(t(18))) == [(B, T.MATCH)]


def test_nudge_hooks_for_statistics(h: Harness) -> None:  # STAT-7
    h.set(A, "maybe", t(19))
    h.set(B, "yes_please", t(19))
    h.run_until(t(19, 1))
    assert MatchLogged("nudge_started", t(19, 1)) in h.effects
    h.set(A, "yes_please", t(19, 10))
    h.run_until(t(19, 11))
    assert MatchLogged("nudge_ended", t(19, 11), "match") in h.effects
    assert MatchLogged("started", t(19, 11)) in h.effects


def test_nudge_end_reason(h: Harness) -> None:
    h.set(A, "maybe", t(19))
    h.set(B, "yes_please", t(19))
    h.run_until(t(19, 1))
    h.clear(B, t(19, 5))
    h.run_until(t(19, 6))
    assert MatchLogged("nudge_ended", t(19, 6), "changed") in h.effects


# --- Both undecided, nudges and durations -----------------------------------------------------


def test_sc_66_both_undecided(h: Harness) -> None:
    h.set(A, "maybe", t(19))
    h.set(B, "maybe", t(19))
    effects = h.run_until(t(19, 1))
    assert notes(effects) == [(A, T.NUDGE), (B, T.NUDGE)]
    assert all(e.actions == (Action.IM_IN,) for e in effects if isinstance(e, Notify))

    assert notes(h.im_in(A, t(19, 5))) == []  # B was already nudged (NOTIF-4)
    assert h.state.moods[A].mood_id == "yes_please"  # type: ignore[union-attr]
    assert h.state.outcome is Outcome.NUDGE
    assert h.im_in(A, t(19, 6)) == []  # A is keen now

    assert sorted(notes(h.im_in(B, t(19, 10)))) == [(A, T.MATCH), (B, T.MATCH)]


def test_partner_who_becomes_undecided_is_nudged_once(h: Harness) -> None:  # NOTIF-17, NOTIF-4
    h.set(A, "maybe", t(19))
    h.set(B, "yes_please", t(19))
    assert notes(h.run_until(t(19, 1))) == [(A, T.NUDGE)]
    h.set(B, "maybe", t(19, 10))
    assert notes(h.run_until(t(19, 11))) == [(B, T.NUDGE)]
    h.set(B, "yes_please", t(19, 20))
    h.set(A, "maybe", t(19, 20))
    assert notes(h.run_until(t(19, 21))) == []


def test_held_nudge_is_not_held_twice(work_quiet: Harness) -> None:  # NOTIF-4, LIFE-14
    h = work_quiet
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.set(B, "maybe", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 1))
    h.set(A, "surprise_me", t(12, 10), duration=timedelta(hours=8))
    h.run_until(t(12, 11))
    assert [n.type for n in h.state.held[B]] == [T.NUDGE]


def test_no_nudge_after_a_match_in_the_same_episode(matched: Harness) -> None:
    matched.set(A, "maybe", t(20, 10))
    assert sorted(notes(matched.run_until(t(20, 11)))) == [(A, T.MATCH_ENDED), (B, T.MATCH_ENDED)]
    matched.set(B, "surprise_me", t(20, 20))
    assert notes(matched.run_until(t(20, 21))) == []


def test_im_in_never_shortens_the_mood(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:  # NOTIF-18
    short = {p: replace(s, default_duration=timedelta(minutes=30)) for p, s in partners.items()}
    h = Harness(make_engine(rules, short))
    h.set(A, "maybe", t(19), duration=timedelta(hours=4))
    h.set(B, "maybe", t(19), duration=timedelta(hours=4))
    h.run_until(t(19, 1))
    h.im_in(A, t(19, 5))
    assert h.state.moods[A].expires_at == t(23)  # type: ignore[union-attr]


def test_extend_with_short_default_adds_time(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:  # LIFE-12
    short = {p: replace(s, default_duration=timedelta(minutes=30)) for p, s in partners.items()}
    h = Harness(make_engine(rules, short))
    h.set(A, "yes_please", t(19), duration=timedelta(hours=2))
    h.run_until(t(20, 30))
    h.extend(A, t(20, 30))
    assert h.state.moods[A].expires_at == t(21, 30)  # type: ignore[union-attr]
    assert h.state.moods[A].remind_at == t(21)  # type: ignore[union-attr]


def test_extend_is_limited_to_24_hours(h: Harness) -> None:  # LIFE-2, LIFE-12
    h.set(A, "yes_please", t(12), duration=timedelta(hours=23))
    h.extend(A, t(12))
    assert h.state.moods[A].expires_at == t(12, day=22)  # type: ignore[union-attr]


def test_sc_67_change_duration_of_running_mood(h: Harness) -> None:
    assert h.engine.change_duration(h.state, A, t(19), duration=timedelta(hours=1)).effects == ()
    h.set(A, "yes_please", t(19))
    h._take(h.engine.change_duration(h.state, A, t(19, 10), duration=timedelta(hours=1)))
    assert h.state.moods[A].expires_at == t(20, 10)  # type: ignore[union-attr]
    assert h.state.moods[A].remind_at == t(19, 40)  # type: ignore[union-attr]
    h._take(h.engine.change_duration(h.state, A, t(19, 15), until=t(6, day=22)))
    assert h.state.moods[A].expires_at == t(6, day=22)  # type: ignore[union-attr]


def test_change_duration_never_shortens_a_match(matched: Harness) -> None:  # LIFE-3, LIFE-18
    before = matched.state.moods[A].expires_at  # type: ignore[union-attr]
    change = matched.engine.change_duration
    matched._take(change(matched.state, A, t(20, 10), duration=timedelta(minutes=30)))
    assert matched.state.moods[A].expires_at == before  # type: ignore[union-attr]
