"""Who may change a partner's data (SRV-1, ENT-7, SC-60)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.frisky.const import (
    CONF_NAME,
    CONF_NOTIFY_SERVICE,
    CONF_PARTNERS,
    CONF_USER_ID,
    DOMAIN,
    PARTNER_A,
    PARTNER_B,
)
from custom_components.frisky.core.models import Action
from custom_components.frisky.notifier import action_id
from custom_components.frisky.options import default_options

from .conftest import NotifyRecorder

MOOD_A = "select.frisky_alex_mood"
DURATION_A = "select.frisky_alex_mood_duration"
SHARE_A = "select.frisky_alex_show_mood"
COUNT_A = "select.frisky_alex_count_matches"
ACCEPT_A = "button.frisky_alex_accept_match"
DECLINE_A = "button.frisky_alex_decline_match"

Call = Callable[[HomeAssistant, Context], Awaitable[Any]]


def _service(service: str, data: dict[str, Any]) -> Call:
    async def call(hass: HomeAssistant, context: Context) -> None:
        await hass.services.async_call(DOMAIN, service, data, blocking=True, context=context)

    return call


def _entity(domain: str, service: str, entity_id: str, **data: Any) -> Call:
    async def call(hass: HomeAssistant, context: Context) -> None:
        await hass.services.async_call(
            domain, service, {"entity_id": entity_id, **data}, blocking=True, context=context
        )

    return call


# Everything partner A owns (SC-60).
ACTIONS_ON_A: dict[str, Call] = {
    "set_mood": _service("set_mood", {"partner": "Alex", "mood": "yes_please"}),
    "clear_mood": _service("clear_mood", {"partner": "Alex"}),
    "extend_mood": _service("extend_mood", {"partner": "Alex"}),
    "respond_to_match": _service("respond_to_match", {"partner": "Alex", "response": "accept"}),
    "mood_select": _entity("select", "select_option", MOOD_A, option="🔥 Yes please"),
    "duration_select": _entity("select", "select_option", DURATION_A, option="2 h"),
    "show_mood_select": _entity("select", "select_option", SHARE_A, option="on"),
    "count_matches_select": _entity("select", "select_option", COUNT_A, option="on"),
    "accept_button": _entity("button", "press", ACCEPT_A),
    "decline_button": _entity("button", "press", DECLINE_A),
}


def _snapshot(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[Any, ...]:
    coordinator = entry.runtime_data
    return (
        coordinator.data.to_dict(),
        {pid: dict(flags) for pid, flags in coordinator.switches.items()},
        dict(coordinator.durations),
        hass.states.get(MOOD_A).state,
        hass.states.get(SHARE_A).state,
    )


@pytest.fixture
async def admin(hass: HomeAssistant) -> User:
    """A household admin who is not a partner."""
    return await hass.auth.async_create_user("Admin", group_ids=[GROUP_ID_ADMIN])


@pytest.mark.parametrize("name", list(ACTIONS_ON_A))
async def test_sc_60_household_member_cannot_change_partner_data(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], name: str
) -> None:
    # SC-60, SRV-1, ENT-7: a non-admin, non-partner user (e.g. a child) is rejected.
    await _service("set_mood", {"partner": "Alex", "mood": "surprise_me"})(hass, Context())
    before = _snapshot(hass, entry)
    with pytest.raises(ServiceValidationError) as err:
        await ACTIONS_ON_A[name](hass, Context(user_id=users["guest"].id))
    assert err.value.translation_key == "not_a_partner"
    assert _snapshot(hass, entry) == before


async def test_sc_60_show_mood_cannot_be_revealed_by_household_member(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User]
) -> None:
    # SC-60, PRIV-1: an ordinary household user must not reveal a mood.
    await _service("set_mood", {"partner": "Alex", "mood": "yes_please"})(
        hass, Context(user_id=users["a"].id)
    )
    for share in (SHARE_A, "select.frisky_sam_show_mood"):
        with pytest.raises(ServiceValidationError):
            await _entity("select", "select_option", share, option="on")(
                hass, Context(user_id=users["guest"].id)
            )
    assert hass.states.get(MOOD_A).state == "unknown"


async def test_sc_60_unknown_user_is_rejected(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # SC-60: a user ID that no longer exists is not trusted.
    with pytest.raises(ServiceValidationError):
        await ACTIONS_ON_A["set_mood"](hass, Context(user_id="0123456789abcdef"))


@pytest.mark.parametrize("name", list(ACTIONS_ON_A))
async def test_sc_60_not_even_an_admin_may_act(
    hass: HomeAssistant, entry: MockConfigEntry, admin: User, name: str
) -> None:
    # SRV-1: an admin who is not one of the two is rejected as well, also on the device page.
    await _service("set_mood", {"partner": "Alex", "mood": "surprise_me"})(hass, Context())
    before = _snapshot(hass, entry)
    with pytest.raises(ServiceValidationError) as err:
        await ACTIONS_ON_A[name](hass, Context(user_id=admin.id))
    assert err.value.translation_key == "not_a_partner"
    assert _snapshot(hass, entry) == before


async def test_sc_60_automation_may_act(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # SRV-1: no user context (automations, scripts).
    await ACTIONS_ON_A["set_mood"](hass, Context())
    await ACTIONS_ON_A["show_mood_select"](hass, Context())
    assert entry.runtime_data.switches[PARTNER_A]["share"] is True


async def test_sc_60_partner_who_is_admin_only_changes_own_data(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User]
) -> None:
    # SRV-1: being an admin does not lift the partner rule.
    await hass.auth.async_update_user(users["a"], group_ids=[GROUP_ID_ADMIN])
    with pytest.raises(ServiceValidationError) as err:
        await _service("set_mood", {"partner": "Sam", "mood": "yes_please"})(
            hass, Context(user_id=users["a"].id)
        )
    assert err.value.translation_key == "not_yours"
    await ACTIONS_ON_A["set_mood"](hass, Context(user_id=users["a"].id))


async def test_sc_60_notification_action_from_other_user_is_ignored(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    admin: User,
) -> None:
    # SC-60, NOTIF-18: a button press only counts from the partner or without a user.
    coordinator = entry.runtime_data
    await _service("set_mood", {"partner": "Alex", "mood": "surprise_me", "duration": "00:30:00"})(
        hass, Context()
    )
    expires = coordinator.data.moods[PARTNER_A].expires_at
    extend = {"action": action_id(entry.entry_id, PARTNER_A, Action.EXTEND)}

    for user in (users["guest"], users["b"], admin):
        hass.bus.async_fire(
            "mobile_app_notification_action", extend, context=Context(user_id=user.id)
        )
        await hass.async_block_till_done()
        assert coordinator.data.moods[PARTNER_A].expires_at == expires

    hass.bus.async_fire(
        "mobile_app_notification_action", extend, context=Context(user_id=users["a"].id)
    )
    await hass.async_block_till_done()
    assert coordinator.data.moods[PARTNER_A].expires_at > expires


async def test_sc_60_partner_of_other_couple_is_rejected(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    notify: NotifyRecorder,
) -> None:
    # SC-60, CFG-1: a non-admin partner of couple 1 is "any other user" for couple 2.
    groups = [GROUP_ID_USER]
    c = await hass.auth.async_create_user("Casey", group_ids=groups)
    d = await hass.auth.async_create_user("Drew", group_ids=groups)
    second = MockConfigEntry(
        domain=DOMAIN,
        title="Second couple",
        data={
            CONF_PARTNERS: {
                PARTNER_A: {
                    CONF_NAME: "Casey",
                    CONF_USER_ID: c.id,
                    CONF_NOTIFY_SERVICE: "notify.mobile_app_alex",
                },
                PARTNER_B: {
                    CONF_NAME: "Drew",
                    CONF_USER_ID: d.id,
                    CONF_NOTIFY_SERVICE: "notify.mobile_app_sam",
                },
            }
        },
        options=default_options("en"),
    )
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError):
        await _service(
            "set_mood",
            {"config_entry_id": second.entry_id, "partner": "Casey", "mood": "yes_please"},
        )(hass, Context(user_id=users["b"].id))  # Sam: no admin ("Alex" is the instance owner)
    assert second.runtime_data.data.moods.get(PARTNER_A) is None
