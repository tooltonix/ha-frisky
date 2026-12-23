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
from custom_components.frisky.core.visibility import own_view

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


def test_sc_06_match_ends_by_active_change(h: Harness) -> None:
    h.set(A, "yes_please", t(19))
    h.set(B, "yes_please", t(19))
    h.run_until(t(19, 2))
    h.set(B, "not_tonight", t(19, 30))
    assert sorted(notes(h.run_until(t(19, 32)))) == [(A, T.MATCH_ENDED), (B, T.MATCH_ENDED)]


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


def test_held_reminder_only_while_the_mood_lasts(work_quiet: Harness) -> None:  # LIFE-15
    h = work_quiet
    h.set(B, "yes_please", t(15), duration=timedelta(hours=1))  # reminder 15:30, gone at 16:00
    assert notes(h.run_until(t(17, 1))) == []
    h.set(B, "yes_please", t(15, 15, day=22), duration=timedelta(hours=2))  # still there at 17:00
    assert notes(h.run_until(t(17, 1, day=22))) == [(B, T.EXPIRY_REMINDER)]


def test_sc_12_night(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    night = QuietWindow(time(23), time(7))
    partners = {**partners, B: replace(partners[B], quiet_hours=(night,))}
    h = Harness(make_engine(rules, partners))
    h.set(B, "yes_please", t(0, 50, day=22))
    h.set(A, "yes_please", t(1, day=22))
    assert notes(h.run_until(t(1, 2, day=22))) == [(A, T.MATCH)]  # held for B
    later = notes(h.run_until(t(7, 1, day=22)))
    assert (B, T.MATCH) not in later  # A's mood expired at 05:00


def test_held_notifications_collapse(work_quiet: Harness) -> None:  # LIFE-16
    h = work_quiet
    h.set(B, "surprise_me", t(12), duration=timedelta(hours=8))
    h.set(A, "yes_please", t(12), duration=timedelta(hours=8))
    h.run_until(t(12, 2))  # match held for B
    h.set(B, "yes_please", t(12, 30), duration=timedelta(hours=8))
    h.run_until(t(12, 32))  # the new match as well
    assert [n.type for n in h.state.held[B]].count(T.MATCH) >= 1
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


def test_sc_55_match_protection(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    h = Harness(make_engine(rules, partners, match_hold=timedelta(hours=2)))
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
    h.set(A, "surprise_me", t(19))
    h.set(B, "surprise_me", t(19))
    assert h.state.moods[A] is not None
    assert h.state.moods[B] is not None
    assert h.state.moods[A].expires_at == t(23)  # type: ignore[union-attr]
    assert h.state.moods[B].expires_at == t(1, day=22)  # type: ignore[union-attr]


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
        h.set("stranger", "surprise_me", t(19))


def test_unknown_mood_is_rejected(h: Harness) -> None:
    with pytest.raises(ValueError, match="unknown_mood"):
        h.set(A, "nope", t(19))


def test_state_roundtrip(matched: Harness) -> None:  # STORE-1
    data = matched.state.to_dict()
    assert CoupleState.from_dict(data) == matched.state


def test_change_cause_is_recorded(h: Harness) -> None:
    h.set(A, "surprise_me", t(19))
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


def test_sanitize_without_changes(h: Harness) -> None:
    h.set(A, "surprise_me", t(19))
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


# --- Durations --------------------------------------------------------------------------------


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


# --- New mood during a match (MATCH-18) --------------------------------------------------------


@pytest.mark.parametrize("accepted", [False, True])
def test_another_fitting_mood_starts_a_new_match(matched: Harness, accepted: bool) -> None:
    h = matched
    if accepted:
        h.respond(A, Response.ACCEPTED, t(20, 5))
        h.respond(B, Response.ACCEPTED, t(20, 6))
    assert notes(h.set(A, "surprise_me", t(20, 10))) == []
    assert own_view(h.state, A)["outcome"] == "none"
    effects = h.run_until(t(20, 11))
    assert sorted(notes(effects)) == [(A, T.MATCH), (B, T.MATCH)]
    assert [e.kind for e in effects if isinstance(e, MatchLogged)] == ["ended", "started"]
    assert h.state.response_result is Response.NONE
    assert h.state.outcome_since == t(20, 11)
    for partner in (A, B):
        view = own_view(h.state, partner)
        assert (view["outcome"], view["can_respond"], view["response"]) == ("match", True, "none")


def test_new_mood_is_not_visible_to_the_other_before_the_evaluation(matched: Harness) -> None:
    h = matched
    before = own_view(h.state, B)
    for mood in ("surprise_me", "not_tonight"):
        h.set(A, mood, t(20, 10))
        assert own_view(h.state, B) == before


def test_quick_correction_keeps_the_match(matched: Harness) -> None:
    h = matched
    h.respond(A, Response.ACCEPTED, t(20, 5))
    h.set(A, "not_tonight", t(20, 10))
    h.set(A, "yes_please", t(20, 10, 20))
    assert own_view(h.state, A)["response"] == "accepted"
    assert notes(h.run_until(t(20, 12))) == []
    assert h.state.episode[A].response is Response.ACCEPTED


def test_clearing_and_choosing_the_same_mood_starts_a_new_match(matched: Harness) -> None:
    h = matched
    h.clear(A, t(20, 10))
    h.set(A, "yes_please", t(20, 10, 20))
    assert own_view(h.state, A)["outcome"] == "none"
    assert sorted(notes(h.run_until(t(20, 12)))) == [(A, T.MATCH), (B, T.MATCH)]


def test_old_match_cannot_be_answered_after_choosing_again(matched: Harness) -> None:
    h = matched
    h.respond(A, Response.ACCEPTED, t(20, 5))
    h.set(A, "surprise_me", t(20, 10))
    assert h.respond(A, Response.DECLINED, t(20, 10, 10)) == []
    # The old acceptance no longer counts, and B learns nothing about it.
    assert notes(h.respond(B, Response.ACCEPTED, t(20, 10, 20))) == [(B, T.ACCEPT_PENDING)]
    assert h.state.response_result is Response.NONE


def test_new_match_drops_messages_held_for_the_old_one(work_quiet: Harness) -> None:
    h = work_quiet
    h.set(A, "yes_please", t(9), duration=timedelta(hours=10))
    h.set(B, "yes_please", t(9), duration=timedelta(hours=10))
    h.run_until(t(9, 1))
    h.set(A, "surprise_me", t(9, 10), duration=timedelta(hours=10))
    h.run_until(t(9, 11))
    assert [n.type for n in h.state.held[B]] == [T.MATCH]


def test_state_without_match_moods_keeps_its_match(matched: Harness) -> None:
    old = matched.state.to_dict()
    del old["match_moods"]  # stored by v0.1.0
    assert own_view(CoupleState.from_dict(old), A)["outcome"] == "match"


def test_own_view_shows_who_accepted(matched: Harness) -> None:  # CARD-4, MATCH-16
    h = matched
    assert own_view(h.state, B)["partner_accepted"] is False
    h.respond(A, Response.ACCEPTED, t(20, 5))
    first, second = own_view(h.state, A), own_view(h.state, B)
    assert (first["response"], first["partner_accepted"]) == ("accepted", False)
    assert (second["response"], second["partner_accepted"]) == ("none", True)
    assert second["can_respond"] is True
    since = first["outcome_since"]
    assert since == second["outcome_since"] == h.state.outcome_since.isoformat()
    assert since < t(20, 5).isoformat()  # MATCH-20: the start of the match, not the answer
    h.respond(B, Response.ACCEPTED, t(20, 12))
    for partner in (A, B):
        view = own_view(h.state, partner)
        assert (view["match_accepted"], view["outcome_since"]) == (True, since)
    assert CoupleState.from_dict(h.state.to_dict()) == h.state


def test_accepting_and_choosing_again_stays_hidden_until_the_evaluation(matched: Harness) -> None:
    h = matched  # PRIV-11
    h.respond(A, Response.ACCEPTED, t(20, 5))
    before = own_view(h.state, B)
    h.set(A, "not_tonight", t(20, 10))
    assert own_view(h.state, B) == before


def test_state_of_v0_1_0_with_a_nudge_is_read(h: Harness) -> None:  # STORE-6
    h.set(A, "yes_please", t(19))
    old = h.state.to_dict()
    old["outcome"] = "nudge"
    old["nudged"] = {B: True}
    old["episode"][B]["notified_nudge"] = True
    old["held"][B] = [
        {"type": "nudge", "release_at": t(20).isoformat(), "actions": ["im_in"], "data": {}}
    ]
    old["moods"][B] = {**old["moods"][A], "mood_id": "maybe"}
    state = CoupleState.from_dict(old)
    assert state.outcome is Outcome.NONE
    assert state.held[B] == ()
    result = h.engine.sanitize(state, t(19, 5))
    assert result.state.moods[B] is None
    assert [e for e in result.effects if isinstance(e, Notify)] == []


# --- keep the end (LIFE-21), withdraw (MATCH-19), end of the match (LIFE-20) --------------------


def test_sc_92_changing_the_mood_keeps_its_end(h: Harness) -> None:
    h.set(A, "yes_please", t(19), timedelta(hours=3))
    before = h.state.moods[A]
    assert before is not None
    h._take(h.engine.set_mood(h.state, A, "surprise_me", t(19, 30), keep_end=True))
    after = h.state.moods[A]
    assert after is not None
    assert (after.mood_id, after.expires_at) == ("surprise_me", before.expires_at)
    state = h.state
    assert h._take(h.engine.set_mood(state, A, "surprise_me", t(19, 40), keep_end=True)) == []
    assert h.state.moods == state.moods


def test_sc_92_without_a_running_mood_the_usual_length_applies(h: Harness) -> None:
    h._take(h.engine.set_mood(h.state, A, "yes_please", t(19), keep_end=True))
    mood = h.state.moods[A]
    assert mood is not None
    assert mood.expires_at == t(23)


def test_sc_94_an_answer_can_be_taken_back(matched: Harness) -> None:
    h = matched
    h.respond(A, Response.ACCEPTED, t(20, 5))
    assert own_view(h.state, A)["can_withdraw"] is True
    assert own_view(h.state, B)["can_withdraw"] is False
    effects = h._take(h.engine.withdraw(h.state, A))
    assert notes(effects) == []  # the other person gets no message
    assert removed(effects) == [A]  # "accepted, waiting" is gone
    first, second = own_view(h.state, A), own_view(h.state, B)
    assert (first["outcome"], first["response"], first["can_respond"]) == ("match", "none", True)
    assert second["partner_accepted"] is False
    h.respond(A, Response.ACCEPTED, t(20, 6))
    h.respond(B, Response.ACCEPTED, t(20, 7))
    assert own_view(h.state, A)["match_accepted"] is True


def test_sc_94_too_late_once_both_accepted(matched: Harness) -> None:
    h = matched
    assert h._take(h.engine.withdraw(h.state, A)) == []  # nothing to take back
    h.respond(A, Response.ACCEPTED, t(20, 5))
    h.respond(B, Response.ACCEPTED, t(20, 6))
    state = h.state
    assert own_view(state, A)["can_withdraw"] is False
    assert h._take(h.engine.withdraw(state, A)) == []
    assert h.state == state


def test_sc_95_the_match_lasts_as_long_as_the_first_mood(h: Harness) -> None:
    h.set(A, "yes_please", t(19), timedelta(hours=1))
    h.set(B, "yes_please", t(19), timedelta(hours=3))
    assert own_view(h.state, A)["match_until"] is None
    h.tick(t(19, 2))
    for partner in (A, B):
        assert own_view(h.state, partner)["match_until"] == t(20).isoformat()
        assert own_view(h.state, partner)["mood"]["extended"] is False
    h.run_until(t(20))
    assert h.state.outcome is Outcome.NONE
    assert own_view(h.state, B)["match_until"] is None


def test_sc_95_a_match_extends_moods_that_end_too_soon(h: Harness) -> None:
    h.set(A, "yes_please", t(19), timedelta(minutes=15))
    h.set(B, "yes_please", t(19), timedelta(hours=3))
    h.tick(t(19, 1))
    first, second = own_view(h.state, A), own_view(h.state, B)
    assert (first["mood"]["extended"], second["mood"]["extended"]) == (True, False)
    assert first["mood"]["expires_at"] == first["match_until"] == t(19, 31).isoformat()
    # a length of their own replaces the extension
    h.set(A, "yes_please", t(19, 5), timedelta(hours=1))
    assert own_view(h.state, A)["mood"]["extended"] is False


def test_sc_95_the_end_does_not_give_away_a_change_of_mind(matched: Harness) -> None:
    h = matched  # PRIV-11
    before = own_view(h.state, B)
    h.clear(A, t(20, 10))
    assert own_view(h.state, B) == before


def _see(h: Harness, partner: str) -> dict:
    return own_view(h.state, partner)


def test_pending_is_only_in_the_own_view(h: Harness) -> None:
    # LIFE-22, PRIV-11
    before = _see(h, B)
    h.set(A, "yes_please", t(20))
    assert _see(h, A)["pending"]["until"] == t(20, 1).isoformat()
    assert _see(h, B) == before
    assert h.state.settled_mood(A) is None
    h.set(B, "yes_please", t(20, 0, 30))
    assert _see(h, A)["pending"]["until"] == t(20, 1).isoformat()  # not moved by B
    assert h.engine.next_wakeup(h.state) == t(20, 1)


def test_pending_ends_by_itself(h: Harness) -> None:
    h.set(A, "yes_please", t(20))
    result = h.engine.tick(h.state, t(20, 1))
    assert not result.state.pending
    assert result.state.settled_mood(A).mood_id == "yes_please"


def test_apply_waits_for_the_other_partner(h: Harness) -> None:
    # LIFE-23: B can still change their mind
    h.set(B, "yes_please", t(20))
    h.set(A, "yes_please", t(20, 0, 10))
    h.state = h.engine.apply_pending(h.state, A, t(20, 0, 20)).state
    assert h.state.outcome is Outcome.NONE
    assert h.state.evaluate_at == t(20, 1)
    result = h.engine.apply_pending(h.state, B, t(20, 0, 30))
    assert result.state.outcome is Outcome.MATCH
    assert result.state.evaluate_at is None


def test_apply_keeps_a_later_change_of_the_other(h: Harness) -> None:
    h.set(A, "yes_please", t(20))
    h.set(B, "yes_please", t(20, 0, 30))
    state = h.engine.apply_pending(h.state, A, t(20, 0, 40)).state
    assert (state.outcome, state.evaluate_at) == (Outcome.NONE, t(20, 1, 30))


def test_cancel_brings_back_mood_and_match(h: Harness) -> None:
    # LIFE-24: also after several changes, and also an answer given before
    h.set(A, "yes_please", t(20))
    h.set(B, "yes_please", t(20))
    h.state = h.engine.tick(h.state, t(20, 1)).state
    h.respond(A, Response.ACCEPTED, t(20, 2))
    before = h.state
    h.set(A, "surprise_me", t(20, 3))
    h.set(A, "not_tonight", t(20, 3, 20))
    result = h.engine.cancel_pending(h.state, A, t(20, 3, 30))
    assert result.state.moods == before.moods
    assert _see(h, B) == own_view(result.state, B)
    assert own_view(result.state, A) == own_view(before, A)
    assert not result.effects


def test_cancel_confirms_if_the_other_accepted_meanwhile(h: Harness) -> None:
    h.set(A, "yes_please", t(20))
    h.set(B, "yes_please", t(20))
    h.state = h.engine.tick(h.state, t(20, 1)).state
    h.respond(A, Response.ACCEPTED, t(20, 2))
    h.set(A, "not_tonight", t(20, 3))
    h.respond(B, Response.ACCEPTED, t(20, 3, 10))
    result = h.engine.cancel_pending(h.state, A, t(20, 3, 20))
    assert result.state.response_result is Response.ACCEPTED


def test_cancel_does_not_revive_an_expired_mood(h: Harness) -> None:
    h.set(A, "yes_please", t(20), timedelta(minutes=15))
    h.state = h.engine.tick(h.state, t(20, 1)).state
    h.set(A, "surprise_me", t(20, 14, 30))
    assert h.engine.cancel_pending(h.state, A, t(20, 15)).state.moods[A] is None
    late = h.engine.tick(h.state, t(20, 15)).state
    assert late.settled_mood(A) is None
    assert late.moods[A] is not None


def test_no_pending_for_longer_or_ended(h: Harness) -> None:
    h.set(A, "yes_please", t(20))
    h.state = h.engine.tick(h.state, t(20, 1)).state
    h.set(A, "yes_please", t(20, 2), timedelta(hours=1))
    assert not h.state.pending
    h.set(A, "surprise_me", t(20, 3))
    h.clear(A, t(20, 3, 10))
    assert not h.state.pending
    assert h.state.settled_mood(A) is None  # hidden from others at once


def test_pending_survives_a_restart(h: Harness) -> None:
    h.set(A, "yes_please", t(20))
    h.state = h.engine.tick(h.state, t(20, 1)).state
    h.set(A, "surprise_me", t(20, 3))
    assert CoupleState.from_dict(h.state.to_dict()) == h.state
    old = h.state.to_dict()
    del old["pending"]  # stored by v0.1.4
    assert not CoupleState.from_dict(old).pending


@pytest.fixture
def telling(rules: RuleSet, partners: dict[str, PartnerSettings]) -> Harness:
    """Both want to hear when the other one has picked a mood (NOTIF-25)."""
    partners = {p: replace(s, choice_push=True) for p, s in partners.items()}
    return Harness(
        Engine(partners=partners, rules=rules, settings=CoupleSettings(), tz=TZ, debounce=DEBOUNCE)
    )


def _tick(h: Harness, now: datetime) -> list[tuple[str, T]]:
    return notes(h._take(h.engine.tick(h.state, now)))


def test_choice_is_told_once_after_the_wait(telling: Harness) -> None:
    h = telling
    assert not notes(h.set(A, "yes_please", t(20)))
    h.set(A, "surprise_me", t(20, 0, 30))
    assert not _tick(h, t(20, 1))
    assert _tick(h, t(20, 1, 30)) == [(B, T.PARTNER_CHOSE)]
    h.set(A, "just_cuddle", t(20, 5))  # another mood is no news
    assert not _tick(h, t(20, 6))
    h.set(A, "just_cuddle", t(20, 7), timedelta(hours=1))
    assert not _tick(h, t(20, 8))


def test_choice_is_told_when_applied_not_when_cancelled(telling: Harness) -> None:
    h = telling
    h.set(A, "yes_please", t(20))
    assert not notes(h._take(h.engine.cancel_pending(h.state, A, t(20, 0, 10))))
    assert not _tick(h, t(20, 1))
    h.set(A, "yes_please", t(20, 2))
    applied = h._take(h.engine.apply_pending(h.state, A, t(20, 2, 10)))
    assert notes(applied) == [(B, T.PARTNER_CHOSE)]


def test_a_no_is_never_told(telling: Harness) -> None:
    # NOTIF-26
    h = telling
    h.set(A, "not_tonight", t(20))
    assert not _tick(h, t(20, 1))
    h.set(A, "yes_please", t(20, 2))
    assert _tick(h, t(20, 3)) == [(B, T.PARTNER_CHOSE)]
    h.set(A, "not_tonight", t(20, 4))
    assert not _tick(h, t(20, 5))


@pytest.mark.parametrize("own", ["not_tonight", "just_cuddle", "yes_please"])
def test_nobody_with_a_mood_is_told(telling: Harness, own: str) -> None:
    # NOTIF-26: a message without a match would say that the moods do not fit
    h = telling
    h.set(B, own, t(20))
    _tick(h, t(20, 1))
    h.effects.clear()
    h.set(A, "yes_please", t(20, 2))
    _tick(h, t(20, 3))
    assert T.PARTNER_CHOSE not in [type_ for _, type_ in notes(h.effects)]


def test_nobody_is_told_unless_both_want_it(
    rules: RuleSet, partners: dict[str, PartnerSettings]
) -> None:
    for only in (A, B):
        some = {**partners, only: replace(partners[only], choice_push=True)}
        h = Harness(
            Engine(partners=some, rules=rules, settings=CoupleSettings(), tz=TZ, debounce=DEBOUNCE)
        )
        h.set(A, "yes_please", t(20))
        assert not _tick(h, t(20, 1))


@pytest.mark.parametrize(("then", "told"), [(None, True), ("not_tonight", False), ("gone", False)])
def test_choice_during_quiet_hours(
    rules: RuleSet, partners: dict[str, PartnerSettings], then: str | None, told: bool
) -> None:
    # LIFE-15: only if it is still true at the end
    partners = {p: replace(s, choice_push=True) for p, s in partners.items()}
    partners[B] = replace(partners[B], quiet_hours=(QuietWindow(time(20), time(21)),))
    h = Harness(
        Engine(partners=partners, rules=rules, settings=CoupleSettings(), tz=TZ, debounce=DEBOUNCE)
    )
    h.set(A, "yes_please", t(20))
    assert not _tick(h, t(20, 1))
    if then == "gone":
        h.clear(A, t(20, 30))
    elif then:
        h.set(A, then, t(20, 30))
    _tick(h, t(20, 31))
    assert _tick(h, t(21)) == ([(B, T.PARTNER_CHOSE)] if told else [])


def test_choice_without_debounce(rules: RuleSet, partners: dict[str, PartnerSettings]) -> None:
    partners = {p: replace(s, choice_push=True) for p, s in partners.items()}
    h = Harness(
        Engine(
            partners=partners, rules=rules, settings=CoupleSettings(), tz=TZ, debounce=timedelta(0)
        )
    )
    assert notes(h.set(A, "yes_please", t(20))) == [(B, T.PARTNER_CHOSE)]
    assert T.PARTNER_CHOSE not in [type_ for _, type_ in notes(h.set(B, "yes_please", t(20, 1)))]
