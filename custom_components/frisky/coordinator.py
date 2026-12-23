"""Home Assistant adapter around the pure core engine (architecture §3)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
import logging
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_NAME,
    CONF_NOTIFY_SERVICE,
    CONF_PARTNERS,
    CONF_USER_ID,
    DEFAULT_DURATION_PRESETS,
    DOMAIN,
    OPT_ACTION_LABELS,
    OPT_DASHBOARD_PATH,
    OPT_DEBOUNCE,
    OPT_DURATION_PRESETS,
    OPT_LANGUAGE,
    OPT_MESSAGES,
    OPT_RETENTION,
    OPT_SUMMARY,
    OPT_SUMMARY_TIME,
    PARTNER_IDS,
    STATE_HIDDEN,
    STATE_NOT_SET,
    STORAGE_VERSION,
)
from .core.engine import CoupleState, Engine, Result
from .core.models import (
    Action,
    Effect,
    FireEvent,
    MatchLogged,
    NotificationType,
    Notify,
    Outcome,
    RemoveNotification,
    Response,
)
from .core.rules import RuleSet
from .core.statistics import MatchLog, next_summary_at, summarize, summary_due
from .core.visibility import own_view, shows_mood, visible_mood
from .notifier import Notifier
from .options import couple_settings, moods_from_options, parse_time, partner_settings

_LOGGER = logging.getLogger(__name__)

type FriskyConfigEntry = ConfigEntry[FriskyCoordinator]

SWITCH_SHARE = "share"
SWITCH_STATISTICS = "statistics"
SWITCH_CHOICE = "choice_push"
UNTIL_RESET = "until_reset"


def duration_label(minutes: int) -> str:
    """Language-neutral label for a duration preset (LIFE-3)."""
    return f"{minutes // 60} h" if minutes % 60 == 0 else f"{minutes} min"


@dataclass(frozen=True, slots=True)
class Partner:
    """A partner as configured in the config entry."""

    partner_id: str
    name: str
    user_id: str
    notify_service: str


class FriskyCoordinator(DataUpdateCoordinator[CoupleState]):
    """Owns the couple state, timers, storage and side effects."""

    config_entry: FriskyConfigEntry

    def __init__(self, hass: HomeAssistant, entry: FriskyConfigEntry) -> None:
        """Create the coordinator for one config entry."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=None)
        self.partners: dict[str, Partner] = {
            pid: Partner(
                pid,
                entry.data[CONF_PARTNERS][pid][CONF_NAME],
                entry.data[CONF_PARTNERS][pid][CONF_USER_ID],
                entry.data[CONF_PARTNERS][pid][CONF_NOTIFY_SERVICE],
            )
            for pid in PARTNER_IDS
        }
        self.rules = RuleSet.from_moods(moods_from_options(entry.options))
        self.switches: dict[str, dict[str, bool]] = {
            pid: {SWITCH_SHARE: False, SWITCH_STATISTICS: False, SWITCH_CHOICE: False}
            for pid in PARTNER_IDS
        }
        self.match_log = MatchLog()
        self.durations: dict[str, str] = {}  # chosen for the running or next mood (LIFE-3)
        self._durations_before: dict[str, str | None] = {}  # brought back by cancelling (LIFE-24)
        self.engine = self._build_engine()
        self.notifier = Notifier(
            hass,
            entry.entry_id,
            {pid: p.notify_service for pid, p in self.partners.items()},
            entry.options[OPT_MESSAGES],
            entry.options[OPT_ACTION_LABELS],
            language=entry.options.get(OPT_LANGUAGE, hass.config.language),
            dashboard_path=entry.options.get(OPT_DASHBOARD_PATH, ""),
        )
        self._store = self._new_store(f"{DOMAIN}.{entry.entry_id}")
        self._stats_store = self._new_store(f"{DOMAIN}.{entry.entry_id}.statistics")
        self._unsub_tick: CALLBACK_TYPE | None = None
        self._unsub_summary: CALLBACK_TYPE | None = None

    # --- lifecycle ---------------------------------------------------------------------------

    @property
    def tz(self) -> ZoneInfo:
        """Instance time zone."""
        return ZoneInfo(self.hass.config.time_zone)

    def _new_store(self, key: str) -> Store[dict[str, Any]]:
        return Store(self.hass, STORAGE_VERSION, key, private=True)

    def _build_engine(self) -> Engine:
        return Engine(
            partners=partner_settings(self.config_entry.options, self.switches),
            rules=self.rules,
            settings=couple_settings(self.config_entry.options),
            tz=ZoneInfo(self.hass.config.time_zone),
            debounce=timedelta(seconds=self.config_entry.options.get(OPT_DEBOUNCE, 60)),
        )

    async def async_load(self) -> None:
        """Restore state and catch up with everything that happened while stopped."""
        now = dt_util.utcnow()
        stored = await self._store.async_load() or {}
        for pid, flags in stored.get("switches", {}).items():
            if pid in self.switches:
                self.switches[pid].update(flags)
        self.durations = {
            pid: choice
            for pid, choice in stored.get("durations", {}).items()
            if pid in self.partners and choice in self.duration_options(pid)
        }
        self.engine = self._build_engine()
        state = self.engine.initial_state(now)
        if "state" in stored:
            try:
                state = CoupleState.from_dict(stored["state"])
            except (KeyError, ValueError, TypeError):
                _LOGGER.warning("Stored state could not be read; starting fresh")
        state = self._align_reset(state, now)
        self.match_log = MatchLog.from_dict(await self._stats_store.async_load() or {})
        self.async_set_updated_data(state)
        await self._apply(self.engine.sanitize(state, now))
        await self._apply(self.engine.tick(self.data, now))  # SC-31
        self._prune_statistics(now)
        self._schedule_summary()

    def _align_reset(self, state: CoupleState, now: datetime) -> CoupleState:
        reset = self.engine.settings.daily_reset_time
        if reset is None and state.next_reset_at is not None:
            return replace(state, next_reset_at=None)
        if reset is not None and state.next_reset_at is None:
            fresh = self.engine.initial_state(now)
            return replace(state, next_reset_at=fresh.next_reset_at)
        return state

    async def async_shutdown(self) -> None:
        """Cancel timers and persist immediately."""
        if self._unsub_tick:
            self._unsub_tick()
            self._unsub_tick = None
        if self._unsub_summary:
            self._unsub_summary()
            self._unsub_summary = None
        await self._store.async_save(self._store_data())
        await self._stats_store.async_save(self.match_log.to_dict())
        await super().async_shutdown()

    async def async_remove_storage(self) -> None:
        """Delete all stored data (STORE-4)."""
        await self._store.async_remove()
        await self._stats_store.async_remove()

    def _store_data(self) -> dict[str, Any]:
        return {
            "state": self.data.to_dict(),
            "switches": self.switches,
            "durations": self.durations,
        }

    # --- applying results ----------------------------------------------------------------------

    async def _apply(self, result: Result) -> None:
        for pid, before in self.data.moods.items():
            if before is not None and result.state.moods.get(pid) is None:
                self.durations.pop(pid, None)  # the choice ends with its mood (LIFE-3)
        for effect in result.effects:
            if isinstance(effect, MatchLogged):  # first, so listeners see matching numbers
                self._log_match(effect)
        self.async_set_updated_data(result.state)
        for effect in result.effects:
            await self._carry_out(effect)
        self._store.async_delay_save(self._store_data, 5)  # STORE-3
        self._schedule_tick()

    async def _carry_out(self, effect: Effect) -> None:
        if isinstance(effect, Notify):
            await self.notifier.async_send(
                effect.partner_id, effect.type, effect.actions, effect.data
            )
        elif isinstance(effect, RemoveNotification):
            await self.notifier.async_remove(effect.partner_id)
        elif isinstance(effect, FireEvent):
            data = {"entry_id": self.config_entry.entry_id, **effect.data}  # NOTIF-14
            self.hass.bus.async_fire(f"{DOMAIN}_{effect.name}", data)

    def _log_match(self, effect: MatchLogged) -> None:
        self.match_log = self.match_log.apply(
            effect,
            consent=self.statistics_consent,
        )
        self._stats_store.async_delay_save(self.match_log.to_dict, 5)

    def _schedule_tick(self) -> None:
        if self._unsub_tick:
            self._unsub_tick()
            self._unsub_tick = None
        wake = self.engine.next_wakeup(self.data)
        if wake is None:
            return

        async def _on_time(now: datetime) -> None:
            self._unsub_tick = None
            await self._apply(self.engine.tick(self.data, max(now, wake)))

        self._unsub_tick = async_track_point_in_utc_time(self.hass, _on_time, wake)

    def _schedule_summary(self) -> None:
        options = self.config_entry.options
        at = parse_time(options.get(OPT_SUMMARY_TIME)) or parse_time("10:00:00")
        assert at is not None  # noqa: S101 - constant fallback
        now_local = dt_util.now(self.tz)
        when = next_summary_at(options.get(OPT_SUMMARY, "off"), now_local, at)
        if when is None:
            return

        async def _on_summary(now: datetime) -> None:
            self._unsub_summary = None
            self._prune_statistics(now)
            due = summary_due(self.match_log, options.get(OPT_SUMMARY, "off"), now, self.tz)
            if due is not None:
                key, count = due
                summary = self.engine.send_summary(
                    self.data, NotificationType(key), now, {"count": str(count)}
                )
                await self._apply(summary)  # STAT-14: respects quiet hours (LIFE-14)
            self._schedule_summary()

        self._unsub_summary = async_track_point_in_utc_time(
            self.hass, _on_summary, dt_util.as_utc(when)
        )

    def _prune_statistics(self, now: datetime) -> None:
        retention = timedelta(days=self.config_entry.options.get(OPT_RETENTION, 365))
        self.match_log = self.match_log.prune(now, retention)  # STAT-8
        self._stats_store.async_delay_save(self.match_log.to_dict, 5)

    # --- queries for entities ------------------------------------------------------------------

    @property
    def statistics_consent(self) -> bool:
        """Both partners consented (STAT-2)."""
        return all(flags[SWITCH_STATISTICS] for flags in self.switches.values())

    def other(self, partner_id: str) -> str:
        """Return the other partner's ID."""
        return self.engine.other(partner_id)

    def shows_mood(self, partner_id: str) -> bool:
        """Whether everybody may see this partner's mood (PRIV-1)."""
        return shows_mood(
            self.engine.partners[partner_id],
            self.engine.partners[self.other(partner_id)],
            reciprocal=self.engine.settings.reciprocal_sharing,
        )

    def visible_mood(self, partner_id: str) -> str:
        """Masked mood state (PRIV-1)."""
        mood = self.data.settled_mood(partner_id)  # LIFE-22
        return visible_mood(
            mood.mood_id if mood else None,
            self.engine.partners[partner_id],
            self.engine.partners[self.other(partner_id)],
            self.rules,
            reciprocal=self.engine.settings.reciprocal_sharing,
        )

    def visible_expiry(self, partner_id: str) -> datetime | None:
        """Expiry, masked under the same rules as the mood."""
        if self.visible_mood(partner_id) in {STATE_HIDDEN, STATE_NOT_SET}:
            return None
        mood = self.data.settled_mood(partner_id)
        return mood.expires_at if mood else None

    @property
    def outcome(self) -> Outcome:
        """Current outcome."""
        return self.data.outcome

    @property
    def match_accepted(self) -> bool:
        """Both partners accepted the current match."""
        return self.data.outcome is Outcome.MATCH and self.data.response_result is Response.ACCEPTED

    def mood_options(self) -> list[str]:
        """Labels for the select entity, plus ``not_set`` to clear the mood (ENT-3)."""
        return [m.label for m in self.rules.moods] + [STATE_NOT_SET]

    def mood_id_for_label(self, label: str) -> str | None:
        """Map a select option back to a mood ID."""
        return next((m.mood_id for m in self.rules.moods if m.label == label), None)

    def duration_options(self, partner_id: str) -> list[str]:
        """Duration presets offered on the dashboard (LIFE-3)."""
        minutes = self.config_entry.options.get(OPT_DURATION_PRESETS, DEFAULT_DURATION_PRESETS)
        default = int(self.engine.partners[partner_id].default_duration.total_seconds() // 60)
        labels = [duration_label(m) for m in sorted({*minutes, default})]
        if self.engine.settings.daily_reset_time is not None:
            labels.append(UNTIL_RESET)
        return labels

    def current_duration(self, partner_id: str) -> str:
        """The choice for the running or next mood, or the partner's default duration."""
        default = int(self.engine.partners[partner_id].default_duration.total_seconds() // 60)
        return self.durations.get(partner_id, duration_label(default))

    def visible_duration(self, partner_id: str) -> str:
        """What others may see: the choice before, while a mood can be cancelled (LIFE-22)."""
        before = self._durations_before.get(partner_id)
        if partner_id not in self.data.pending:
            return self.current_duration(partner_id)
        default = int(self.engine.partners[partner_id].default_duration.total_seconds() // 60)
        return before or duration_label(default)

    async def async_set_duration(self, partner_id: str, option: str) -> None:
        """Choose a duration: for the running mood at once, otherwise for the next one (LIFE-3)."""
        if option not in self.duration_options(partner_id):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="unknown_duration"
            )
        self.durations[partner_id] = option
        duration, until_reset = self._chosen_duration(partner_id)
        await self._apply(
            self.engine.change_duration(
                self.data,
                partner_id,
                dt_util.utcnow(),
                duration=duration,
                until=self.data.next_reset_at if until_reset else None,
            )
        )

    def _remember_duration(
        self, partner_id: str, duration: timedelta | None, *, until_reset: bool
    ) -> None:
        """Let the duration select show what applies to the mood being set (LIFE-3)."""
        label = UNTIL_RESET if until_reset else None
        if duration is not None:
            label = duration_label(int(duration.total_seconds() // 60))
        if label is not None and label in self.duration_options(partner_id):
            self.durations[partner_id] = label
        else:
            self.durations.pop(partner_id, None)

    def _chosen_duration(self, partner_id: str) -> tuple[timedelta | None, bool]:
        choice = self.current_duration(partner_id)
        if choice == UNTIL_RESET:
            return None, True
        value, unit = choice.split(" ")
        minutes = int(value) * 60 if unit == "h" else int(value)
        return timedelta(minutes=minutes), False

    async def async_set_mood_with_preset(self, partner_id: str, mood_id: str) -> None:
        """Set a mood from the dashboard (ENT-4).

        A duration chosen beforehand applies. The choice for a mood that is still running belongs
        to that mood, so a new one starts with the default duration again (LIFE-3).
        """
        if self.data.moods.get(partner_id) is not None:
            self.durations.pop(partner_id, None)
        duration, until_reset = self._chosen_duration(partner_id)
        await self.async_set_mood(partner_id, mood_id, duration=duration, until_reset=until_reset)

    def own_view(self, partner_id: str) -> dict[str, Any]:
        """Everything one partner may see about themselves (SRV-4)."""
        view = own_view(self.data, partner_id)
        reset = self.data.next_reset_at
        default = self.engine.partners[partner_id].default_duration
        minutes = self.config_entry.options.get(OPT_DURATION_PRESETS, DEFAULT_DURATION_PRESETS)
        default_minutes = int(default.total_seconds() // 60)
        return {
            "partner": partner_id,
            "name": self.partners[partner_id].name,
            **view,
            "partner_name": self.partners[self.other(partner_id)].name,
            "partner_mood": self._shared_mood(self.other(partner_id)),
            "show_mood_needs_both": self.engine.settings.reciprocal_sharing,
            "show_mood": self.switches[partner_id][SWITCH_SHARE],
            "count_matches": self.switches[partner_id][SWITCH_STATISTICS],
            "choice_push": self.switches[partner_id][SWITCH_CHOICE],
            "statistics": self._statistics_overview() if self.statistics_consent else None,
            "moods": [
                {"mood_id": m.mood_id, "name": m.name, "emoji": m.emoji, "image": m.image}
                for m in self.rules.moods
            ],
            "durations": sorted({*minutes, default_minutes}),
            "default_duration": default_minutes,
            "until_reset": reset.isoformat() if reset else None,
        }

    def _shared_mood(self, partner_id: str) -> dict[str, Any] | None:
        """A partner's mood for the other one's card, or None while it is hidden (PRIV-1)."""
        if not self.shows_mood(partner_id):
            return None
        active = self.data.settled_mood(partner_id)  # LIFE-22
        mood = self.rules.get(active.mood_id) if active else None
        shared: dict[str, Any] = {"name": self.partners[partner_id].name, "mood": None}
        if active and mood:
            shared["mood"] = {
                "name": mood.name,
                "emoji": mood.emoji,
                "image": mood.image,
                "set_at": active.set_at.isoformat(),
                "expires_at": active.expires_at.isoformat(),
            }
        return shared

    def _statistics_overview(self) -> dict[str, dict[str, int]]:
        """Return counts only, for the last 7 and 30 days including today (STAT-19)."""
        today = dt_util.now(self.tz).date()
        overview = {}
        for days in (7, 30):
            result = self.statistics(today - timedelta(days=days - 1), today, include_entries=False)
            overview[f"last_{days}_days"] = {
                "matches": result["matches_total"],
                "accepted": result["accepted_total"],
            }
        return overview

    # --- ownership ---------------------------------------------------------------------------

    def partner_for_user(self, user_id: str | None) -> str | None:
        """Return the partner ID of an HA user, if the user is a partner."""
        return next((p.partner_id for p in self.partners.values() if p.user_id == user_id), None)

    def check_owner(self, user_id: str | None, partner_id: str) -> None:
        """Who may change a partner's data (SRV-1, ENT-7, SC-60).

        A person may only change their own data, administrators included. Calls without a user
        (automations) are allowed, because nobody can tell who is behind them.
        """
        caller = self.partner_for_user(user_id)
        if user_id is None or caller == partner_id:
            return
        key = "not_a_partner" if caller is None else "not_yours"
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key=key)

    def check_statistics_access(self, user_id: str | None) -> None:
        """Statistics are for the partners and automations only (STAT-12)."""
        if user_id is not None and self.partner_for_user(user_id) is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_a_partner")

    def resolve_partner(self, value: str) -> str:
        """Resolve a partner given by ID, display name or HA user ID."""
        lowered = value.casefold()
        for partner in self.partners.values():
            if lowered in {partner.partner_id, partner.name.casefold(), partner.user_id.casefold()}:
                return partner.partner_id
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_partner")

    # --- commands ----------------------------------------------------------------------------

    async def async_set_mood(
        self,
        partner_id: str,
        mood_id: str,
        *,
        duration: timedelta | None = None,
        until_reset: bool = False,
        keep_end: bool = False,
    ) -> None:
        """Set a mood; with ``keep_end`` a running one keeps its end (LIFE-21)."""
        if self.rules.get(mood_id) is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_mood")
        until = None
        if until_reset:
            if self.data.next_reset_at is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="no_reset_time"
                )
            until = self.data.next_reset_at
        keep_end = keep_end and self.data.moods.get(partner_id) is not None
        if partner_id not in self.data.pending:
            self._durations_before[partner_id] = self.durations.get(partner_id)
        if not keep_end:
            self._remember_duration(partner_id, duration, until_reset=until_reset)
        now = dt_util.utcnow()
        await self._apply(
            self.engine.set_mood(
                self.data,
                partner_id,
                mood_id,
                now,
                duration=duration,
                until=until,
                keep_end=keep_end,
            )
        )

    async def async_apply_pending(self, partner_id: str) -> None:
        """Let the mood just picked count at once (LIFE-23)."""
        await self._apply(self.engine.apply_pending(self.data, partner_id, dt_util.utcnow()))

    async def async_cancel_pending(self, partner_id: str) -> None:
        """Take back the mood just picked (LIFE-24)."""
        if partner_id not in self.data.pending:
            return
        before = self._durations_before.pop(partner_id, None)
        if before is None:
            self.durations.pop(partner_id, None)
        else:
            self.durations[partner_id] = before
        await self._apply(self.engine.cancel_pending(self.data, partner_id, dt_util.utcnow()))

    async def async_clear_mood(self, partner_id: str) -> None:
        """Clear a mood."""
        await self._apply(self.engine.clear_mood(self.data, partner_id, dt_util.utcnow()))

    async def async_extend(self, partner_id: str, duration: timedelta | None = None) -> None:
        """Extend a mood."""
        await self._apply(self.engine.extend(self.data, partner_id, dt_util.utcnow(), duration))

    async def async_respond(self, partner_id: str, response: Response) -> None:
        """Accept or decline the current match."""
        await self._apply(self.engine.respond(self.data, partner_id, response, dt_util.utcnow()))

    async def async_withdraw(self, partner_id: str) -> None:
        """Take back an acceptance (MATCH-19)."""
        await self._apply(self.engine.withdraw(self.data, partner_id))

    async def async_handle_action(self, partner_id: str, action: Action) -> None:
        """Handle a tapped notification button."""
        handlers: Mapping[Action, Callable[[], Any]] = {
            Action.ACCEPT: lambda: self.async_respond(partner_id, Response.ACCEPTED),
            Action.DECLINE: lambda: self.async_respond(partner_id, Response.DECLINED),
            Action.WITHDRAW: lambda: self.async_withdraw(partner_id),
            Action.EXTEND: lambda: self.async_extend(partner_id),
        }
        await handlers[action]()

    async def async_set_switch(self, partner_id: str, kind: str, *, value: bool) -> None:
        """Toggle a partner's sharing or statistics consent."""
        consent_before = self.statistics_consent
        self.switches[partner_id][kind] = value
        self.engine = self._build_engine()
        if consent_before and not self.statistics_consent:
            self.match_log = self.match_log.stop_recording(dt_util.utcnow())  # STAT-3
            self._stats_store.async_delay_save(self.match_log.to_dict, 5)
        await self._apply(Result(self.data))

    def statistics(
        self, start: date | None, end: date | None, *, include_entries: bool
    ) -> dict[str, Any]:
        """Evaluate the match log (STAT-11)."""
        today = dt_util.now(self.tz).date()
        return summarize(
            self.match_log,
            start or today - timedelta(days=30),
            end or today,
            self.tz,
            include_entries=include_entries,
        )

    @callback
    def async_clear_statistics(self) -> None:
        """Delete the match log (STAT-9)."""
        self.match_log = self.match_log.clear()
        self._stats_store.async_delay_save(self.match_log.to_dict, 0)
        self.async_update_listeners()
