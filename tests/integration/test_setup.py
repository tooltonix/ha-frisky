"""End-to-end behaviour of the integration inside Home Assistant."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.models import User
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.frisky.const import DOMAIN

from .conftest import NotifyRecorder

MOOD_A = "select.frisky_alex_mood"
MOOD_B = "select.frisky_sam_mood"
SHARE_A = "select.frisky_alex_show_mood"
SHARE_B = "select.frisky_sam_show_mood"
RESULT = "sensor.frisky_result"
MATCH = "binary_sensor.frisky_match"
ACCEPTED = "binary_sensor.frisky_match_accepted"


async def _select(hass: HomeAssistant, entity_id: str, option: str, user: User) -> None:
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": option},
        blocking=True,
        context=Context(user_id=user.id),
    )


async def _debounce(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_entities_are_created_hidden(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # ENT-8, SC-26
    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert {e.entity_id for e in entries} >= {MOOD_A, MOOD_B, SHARE_A, SHARE_B, RESULT, MATCH}
    assert all(e.hidden_by is er.RegistryEntryHider.INTEGRATION for e in entries)


async def test_moods_are_masked_by_default(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User]
) -> None:
    # SC-20, PRIV-1, SC-99, PRIV-5: whether a mood is set cannot be told either
    before = hass.states.get(MOOD_A)
    assert before.state == "unknown"
    await _select(hass, MOOD_A, "🧊 Not tonight", users["a"])
    state = hass.states.get(MOOD_A)
    assert state.state == "unknown"  # ENT-3
    assert "hidden" not in state.attributes["options"]
    assert state is before
    assert set(state.attributes) == {"options", "friendly_name"}  # ENT-2: no hint in attributes
    assert hass.states.get("sensor.frisky_alex_mood_expires").state == "unknown"


async def test_reciprocal_sharing_reveals(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-21
    await _select(hass, MOOD_A, "🎲 Surprise me", users["a"])
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": SHARE_A, "option": "on"},
        blocking=True,
        context=Context(user_id=users["a"].id),
    )
    assert hass.states.get(MOOD_A).state == "unknown"
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": SHARE_B, "option": "on"},
        blocking=True,
        context=Context(user_id=users["b"].id),
    )
    assert hass.states.get(MOOD_A).state == "not_set"  # LIFE-22: can still be cancelled
    await _debounce(hass, freezer)
    assert hass.states.get(MOOD_A).state == "🎲 Surprise me"


async def test_partner_cannot_touch_other_entities(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User]
) -> None:
    # SC-25, ENT-7
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": SHARE_B, "option": "on"},
            blocking=True,
            context=Context(user_id=users["a"].id),
        )
    with pytest.raises(ServiceValidationError):
        await _select(hass, MOOD_B, "🔥 Yes please", users["a"])
    assert hass.states.get(SHARE_B).state == "off"
    assert hass.states.get(MOOD_B).state == "unknown"


async def test_hidden_option_cannot_be_selected(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User]
) -> None:
    # ENT-3
    with pytest.raises(ServiceValidationError):
        await _select(hass, MOOD_A, "hidden", users["a"])


async def test_match_flow_with_notifications(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    notify: NotifyRecorder,
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-01, SC-50, NOTIF-11, NOTIF-14
    events = async_capture_events(hass, f"{DOMAIN}_outcome_changed")
    await _select(hass, MOOD_A, "🔥 Yes please", users["a"])
    await _select(hass, MOOD_B, "🎲 Surprise me", users["b"])
    assert hass.states.get(RESULT).state == "none"  # debounce pending
    await _debounce(hass, freezer)

    assert hass.states.get(RESULT).state == "match"
    assert hass.states.get(MATCH).state == "on"
    assert notify.messages("mobile_app_alex") == ["It's a match 🔥"]
    _, data = next(c for c in notify.calls if c[0] == "mobile_app_sam")
    assert "title" not in data  # empty default title (NOTIF-11)
    assert [a["title"] for a in data["data"]["actions"]] == ["Accept", "Decline"]
    assert data["data"]["tag"].startswith(f"{DOMAIN}_")
    assert events[-1].data == {"entry_id": entry.entry_id, "from": "none", "to": "match"}

    accept_a = data["data"]["actions"][0]["action"].replace("partner_b", "partner_a")
    accept_b = data["data"]["actions"][0]["action"]
    notify.reset()
    hass.bus.async_fire("mobile_app_notification_action", {"action": accept_a})
    await hass.async_block_till_done()
    assert notify.messages() == ["You're in. Just one more yes to go …"]
    notify.reset()
    hass.bus.async_fire("mobile_app_notification_action", {"action": accept_b})
    await hass.async_block_till_done()
    assert notify.messages() == ["Match confirmed", "Match confirmed"]
    assert hass.states.get(ACCEPTED).state == "on"


async def test_foreign_action_is_ignored(
    hass: HomeAssistant, entry: MockConfigEntry, notify: NotifyRecorder
) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": "SOMETHING_ELSE"})
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"{DOMAIN.upper()}|x|y|z"})
    await hass.async_block_till_done()
    assert notify.calls == []


async def test_services_and_ownership(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # SRV-1, SC-23
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set_mood",
            {"partner": "partner_b", "mood": "yes_please"},
            blocking=True,
            context=Context(user_id=users["a"].id),
        )
    await hass.services.async_call(
        DOMAIN,
        "set_mood",
        {"partner": "Sam", "mood": "yes_please", "duration": "02:00:00"},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN, "set_mood", {"partner": "partner_a", "mood": "yes_please"}, blocking=True
    )
    await _debounce(hass, freezer)
    assert hass.states.get(RESULT).state == "match"
    await hass.services.async_call(
        DOMAIN, "respond_to_match", {"partner": "partner_a", "response": "decline"}, blocking=True
    )
    assert hass.states.get(RESULT).state == "none"
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_mood", {"partner": "partner_a", "mood": "nope"}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_mood", {"partner": "nobody", "mood": "surprise_me"}, blocking=True
        )


async def test_statistics_require_both_consents(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-40, SC-42, SC-43, STAT-12
    for user, name in ((users["a"], "alex"), (users["b"], "sam")):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": f"select.frisky_{name}_count_matches", "option": "on"},
            blocking=True,
            context=Context(user_id=user.id),
        )
    await hass.services.async_call(
        DOMAIN, "set_mood", {"partner": "partner_a", "mood": "yes_please"}, blocking=True
    )
    await hass.services.async_call(
        DOMAIN, "set_mood", {"partner": "partner_b", "mood": "yes_please"}, blocking=True
    )
    await _debounce(hass, freezer)
    stats = await hass.services.async_call(
        DOMAIN,
        "get_statistics",
        {},
        blocking=True,
        return_response=True,
        context=Context(user_id=users["a"].id),
    )
    assert stats["matches_total"] == 1
    assert "mood" not in str(stats["entries"])
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "get_statistics",
            {},
            blocking=True,
            return_response=True,
            context=Context(user_id=users["guest"].id),
        )
    await hass.services.async_call(
        DOMAIN, "clear_statistics", {}, blocking=True, context=Context(user_id=users["b"].id)
    )
    stats = await hass.services.async_call(
        DOMAIN, "get_statistics", {}, blocking=True, return_response=True
    )
    assert stats["matches_total"] == 0


async def test_state_survives_reload(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User]
) -> None:
    # SC-30, STORE-1
    await _select(hass, MOOD_A, "🔥 Yes please", users["a"])
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": SHARE_A, "option": "on"},
        blocking=True,
        context=Context(user_id=users["a"].id),
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SHARE_A).state == "on"
    assert hass.states.get(MOOD_A).state == "unknown"  # set, but not shared reciprocally


async def test_unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    with pytest.raises(ServiceValidationError):  # services stay registered (action-setup rule)
        await hass.services.async_call(
            DOMAIN, "set_mood", {"partner": "partner_a", "mood": "surprise_me"}, blocking=True
        )


async def test_buttons_select_and_services(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    notify: NotifyRecorder,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _select(hass, MOOD_A, "🔥 Yes please", users["a"])
    await _select(hass, MOOD_B, "🔥 Yes please", users["b"])
    await _debounce(hass, freezer)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.frisky_sam_decline_match"},
        blocking=True,
        context=Context(user_id=users["b"].id),
    )
    assert hass.states.get(RESULT).state == "none"
    assert notify.clears("mobile_app_sam") == 1  # NOTIF-20
    await _select(hass, MOOD_A, "not_set", users["a"])
    await hass.services.async_call(
        DOMAIN, "set_mood", {"partner": "partner_b", "mood": "surprise_me"}, blocking=True
    )
    await hass.services.async_call(DOMAIN, "extend_mood", {"partner": "partner_b"}, blocking=True)
    await hass.services.async_call(DOMAIN, "clear_mood", {"partner": "partner_b"}, blocking=True)
    await _debounce(hass, freezer)
    assert entry.runtime_data.data.moods["partner_b"] is None
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set_mood",
            {"partner": "partner_a", "mood": "surprise_me", "until_reset": True},
            blocking=True,
        )


async def test_failing_notify_service_is_tolerated(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # NOTIF-3
    hass.services.async_remove("notify", "mobile_app_alex")
    await _select(hass, MOOD_A, "🔥 Yes please", users["a"])
    await _select(hass, MOOD_B, "🔥 Yes please", users["b"])
    await _debounce(hass, freezer)
    assert hass.states.get(RESULT).state == "match"
    assert "Notification to partner_a failed" in caplog.text
    assert "Yes please" not in caplog.text  # PRIV-3


async def test_monthly_summary(
    hass: HomeAssistant,
    entry_data: dict,
    notify: NotifyRecorder,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-45
    from custom_components.frisky.options import default_options  # noqa: PLC0415

    freezer.move_to("2026-11-20 19:00:00+00:00")
    options = {**default_options("en"), "statistics_summary": "monthly", "summary_time": "10:00:00"}
    config_entry = MockConfigEntry(domain=DOMAIN, data=entry_data, options=options, title="Frisky")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    for user, name in ((users["a"], "alex"), (users["b"], "sam")):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": f"select.frisky_{name}_count_matches", "option": "on"},
            blocking=True,
            context=Context(user_id=user.id),
        )
    await hass.services.async_call(
        DOMAIN, "set_mood", {"partner": "partner_a", "mood": "yes_please"}, blocking=True
    )
    await hass.services.async_call(
        DOMAIN, "set_mood", {"partner": "partner_b", "mood": "yes_please"}, blocking=True
    )
    await _debounce(hass, freezer)
    notify.reset()
    freezer.move_to("2026-12-01 09:00:30+00:00")  # 10:00:30 in UTC+1 (test default zone differs)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    freezer.move_to("2026-12-01 18:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert notify.messages() == ["This month: 1 match 🔥", "This month: 1 match 🔥"]  # I18N-12


async def test_corrupt_storage_starts_fresh(
    hass: HomeAssistant, entry_data: dict, notify: NotifyRecorder, hass_storage: dict
) -> None:
    from custom_components.frisky.options import default_options  # noqa: PLC0415

    config_entry = MockConfigEntry(
        domain=DOMAIN, data=entry_data, options=default_options("en"), title="Frisky"
    )
    hass_storage[f"{DOMAIN}.{config_entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{config_entry.entry_id}",
        "data": {"state": {"broken": True}, "switches": {"partner_a": {"share": True}}},
    }
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(RESULT).state == "none"
    assert hass.states.get(SHARE_A).state == "on"


async def test_remove_entry_deletes_storage(
    hass: HomeAssistant, entry: MockConfigEntry, hass_storage: dict
) -> None:
    # STORE-4
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}.{entry.entry_id}" not in hass_storage


DURATION_A = "select.frisky_alex_mood_duration"


async def test_duration_presets(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # LIFE-3, ENT-4
    state = hass.states.get(DURATION_A)
    assert state.state == "unknown"  # PRIV-1: hidden together with the mood
    assert state.attributes["options"] == ["15 min", "30 min", "1 h", "2 h"]
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": DURATION_A, "option": "1 h"},
        blocking=True,
        context=Context(user_id=users["a"].id),
    )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": DURATION_A, "option": "2 h"},
            blocking=True,
            context=Context(user_id=users["b"].id),
        )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": SHARE_A, "option": "on"},
        blocking=True,
        context=Context(user_id=users["a"].id),
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": SHARE_B, "option": "on"},
        blocking=True,
        context=Context(user_id=users["b"].id),
    )
    before = dt_util.utcnow()
    await _select(hass, MOOD_A, "🎲 Surprise me", users["a"])
    await _debounce(hass, freezer)  # LIFE-22
    expires = dt_util.parse_datetime(hass.states.get("sensor.frisky_alex_mood_expires").state)
    assert timedelta(minutes=59) < expires - before <= timedelta(minutes=61)
    assert hass.states.get(DURATION_A).state == "1 h"


async def test_until_reset_preset(
    hass: HomeAssistant, entry_data: dict, notify: NotifyRecorder, users: dict[str, User]
) -> None:
    from custom_components.frisky.options import default_options  # noqa: PLC0415

    options = {**default_options("en"), "daily_reset_time": "06:00:00"}
    config_entry = MockConfigEntry(domain=DOMAIN, data=entry_data, options=options, title="Frisky")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(DURATION_A).attributes["options"][-1] == "until_reset"
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": DURATION_A, "option": "until_reset"},
        blocking=True,
        context=Context(user_id=users["a"].id),
    )
    await _select(hass, MOOD_A, "🎲 Surprise me", users["a"])
    coordinator = config_entry.runtime_data
    assert coordinator.data.moods["partner_a"].expires_at == coordinator.data.next_reset_at


async def test_sc_67_duration_of_a_running_mood(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # LIFE-3: applies at once, belongs to this mood only, the next one starts with 15 minutes
    def remaining() -> timedelta:
        return entry.runtime_data.data.moods["partner_a"].expires_at - dt_util.utcnow()

    for pid in ("partner_a", "partner_b"):
        await entry.runtime_data.async_set_switch(pid, "share", value=True)
    await _select(hass, MOOD_A, "🎲 Surprise me", users["a"])
    assert remaining() == timedelta(minutes=15)
    await _debounce(hass, freezer)  # LIFE-22: shown once the choice counts
    freezer.tick(timedelta(minutes=9))
    await _select(hass, DURATION_A, "2 h", users["a"])
    assert remaining() == timedelta(hours=2)
    assert hass.states.get(DURATION_A).state == "2 h"

    await _select(hass, MOOD_A, "🔥 Yes please", users["a"])
    assert remaining() == timedelta(minutes=15)
    await _debounce(hass, freezer)
    assert hass.states.get(DURATION_A).state == "15 min"

    await _select(hass, DURATION_A, "1 h", users["a"])
    await _debounce(hass, freezer)
    for _ in range(2):  # reminder, then expiry
        freezer.tick(timedelta(minutes=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert hass.states.get(MOOD_A).state == "not_set"
    assert hass.states.get(DURATION_A).state == "15 min"  # reset on expiry


async def test_service_duration_is_shown(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    # LIFE-3: the select shows a duration passed to the service if it is one of the choices
    for pid in ("partner_a", "partner_b"):
        await entry.runtime_data.async_set_switch(pid, "share", value=True)
    for duration, shown in (("02:00:00", "2 h"), ("00:45:00", "15 min")):
        await hass.services.async_call(
            DOMAIN,
            "set_mood",
            {"partner": "partner_a", "mood": "surprise_me", "duration": duration},
            blocking=True,
        )
        await _debounce(hass, freezer)
        assert hass.states.get(DURATION_A).state == shown


async def test_sc_91_entities_do_not_tell_when_something_happened(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # PRIV-13: neither a changed state nor a new time stamp until the match itself
    before = {s.entity_id: s for s in hass.states.async_all() if "frisky" in s.entity_id}
    stamps = {entity_id: s.last_reported for entity_id, s in before.items()}
    freezer.tick(timedelta(minutes=5))
    await _select(hass, MOOD_A, "🎲 Surprise me", users["a"])
    await _select(hass, DURATION_A, "2 h", users["a"])
    freezer.tick(timedelta(minutes=5))
    await _select(hass, MOOD_A, "🧊 Not tonight", users["a"])
    await _debounce(hass, freezer)
    after = {s.entity_id: s for s in hass.states.async_all() if "frisky" in s.entity_id}
    assert {entity_id: s.last_reported for entity_id, s in after.items()} == stamps
    assert {k: (s.state, s.attributes) for k, s in after.items()} == {
        k: (s.state, s.attributes) for k, s in before.items()
    }


async def test_sc_91_buttons_do_not_tell_who_answered(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    freezer: FrozenDateTimeFactory,
) -> None:
    # PRIV-13: a button of Home Assistant normally shows when it was pressed last
    await _select(hass, MOOD_A, "🔥 Yes please", users["a"])
    await _select(hass, MOOD_B, "🔥 Yes please", users["b"])
    await _debounce(hass, freezer)
    button = "button.frisky_alex_accept_match"
    before = hass.states.get(button)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": button},
        blocking=True,
        context=Context(user_id=users["a"].id),
    )
    assert entry.runtime_data.own_view("partner_b")["partner_accepted"] is True
    assert hass.states.get(button) is before
    assert before.state == "unknown"
