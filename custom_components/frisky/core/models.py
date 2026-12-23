"""Domain models of the pure core."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from enum import StrEnum


class Outcome(StrEnum):
    """Result of comparing both partners' moods (03-matching)."""

    NONE = "none"
    MATCH = "match"


class Response(StrEnum):
    """A partner's answer to a match (MATCH-10)."""

    NONE = "none"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class ChangeCause(StrEnum):
    """Why moods changed before an evaluation; decides between notify and silent end."""

    ACTIVE = "active"
    EXPIRED = "expired"
    RESET = "reset"
    CLEARED_AFTER_MATCH = "cleared_after_match"
    DECLINED = "declined"
    SYSTEM = "system"


class NotificationType(StrEnum):
    """Notification types (05-notifications)."""

    ACCEPT_PENDING = "accept_pending"
    MATCH = "match"
    MATCH_ACCEPTED = "match_accepted"
    MATCH_DECLINED = "match_declined"
    MATCH_ENDED = "match_ended"
    PARTNER_CHOSE = "partner_chose"
    EXPIRY_REMINDER = "expiry_reminder"
    SELF_CONFIRMATION = "self_confirmation"
    SUMMARY_WEEKLY = "summary_weekly"
    SUMMARY_MONTHLY = "summary_monthly"


class Action(StrEnum):
    """Notification buttons (MATCH-9, NOTIF-8); *withdraw* only exists on the card (MATCH-19)."""

    ACCEPT = "accept"
    DECLINE = "decline"
    WITHDRAW = "withdraw"
    EXTEND = "extend"


@dataclass(frozen=True, slots=True)
class Mood:
    """A user-defined mood (02-moods)."""

    mood_id: str
    name: str
    order: int
    emoji: str = ""
    image: str = ""  # shown by the card instead of the emoji
    blocks_all: bool = False
    matches_with: frozenset[str] = frozenset()

    @property
    def label(self) -> str:
        """Display label: emoji and name (02-moods §1)."""
        return f"{self.emoji} {self.name}" if self.emoji else self.name


@dataclass(frozen=True, slots=True)
class QuietWindow:
    """A recurring window without notifications (LIFE-13).

    ``weekdays`` uses ``datetime.weekday()`` numbering (Monday = 0) and refers to the day the
    window starts. ``end <= start`` means the window spans midnight.
    """

    start: time
    end: time
    weekdays: frozenset[int] = frozenset(range(7))


@dataclass(frozen=True, slots=True)
class PartnerSettings:
    """Per-partner configuration."""

    partner_id: str
    default_duration: timedelta = timedelta(minutes=15)
    share: bool = False
    self_confirmation: bool = False
    statistics_consent: bool = False
    choice_push: bool = False  # only works while both want it (NOTIF-25)
    quiet_hours: tuple[QuietWindow, ...] = ()


@dataclass(frozen=True, slots=True)
class ActiveMood:
    """A mood a partner has set (LIFE-1)."""

    mood_id: str
    set_at: datetime
    expires_at: datetime
    remind_at: datetime | None = None
    extended: bool = False  # a match moved the end (LIFE-18)


@dataclass(frozen=True, slots=True)
class PendingMood:
    """The time a partner has to think again after picking a mood (LIFE-22).

    One per partner: the shared evaluation time would tell that the other one did something.
    """

    since: datetime
    until: datetime
    previous: ActiveMood | None = None  # what others still see, and what cancelling brings back


@dataclass(frozen=True, slots=True)
class CoupleSettings:
    """Per-couple configuration (08-configuration-flow §3)."""

    match_hold: timedelta = timedelta(minutes=30)
    reciprocal_sharing: bool = True
    expiry_reminder: timedelta = timedelta(minutes=30)
    clear_after_match: timedelta | None = None
    daily_reset_time: time | None = None


@dataclass(frozen=True, slots=True)
class PartnerEpisode:
    """Per-partner delivery and response state within an episode (NOTIF-4, MATCH-10)."""

    notified_match: bool = False
    response: Response = Response.NONE


@dataclass(frozen=True, slots=True)
class Notify:
    """Effect: send a notification to one partner."""

    partner_id: str
    type: NotificationType
    actions: tuple[Action, ...] = ()
    data: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RemoveNotification:
    """Effect: remove the outcome notification from a partner's device (NOTIF-21)."""

    partner_id: str


@dataclass(frozen=True, slots=True)
class FireEvent:
    """Effect: fire a Home Assistant event with privacy-safe data (NOTIF-14)."""

    name: str
    data: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class MatchLogged:
    """Effect: statistics hook (10-statistics). ``kind`` is started, responded or ended."""

    kind: str
    at: datetime
    value: str = ""


type Effect = Notify | RemoveNotification | FireEvent | MatchLogged
