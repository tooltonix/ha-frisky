"""The signed-in partner's own view over WebSocket (SRV-4 … SRV-6, PRIV-10 … PRIV-12)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
import json
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import (
    CLIENT_ID,
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.frisky.const import DOMAIN, PARTNER_A, PARTNER_B

from .conftest import NotifyRecorder

SUBSCRIBE = {"type": "frisky/subscribe_own"}


class Viewer:
    """One signed-in user with an open subscription."""

    def __init__(self, client: Any) -> None:
        self.client = client

    async def subscribe(self) -> Any:
        """Subscribe and return the reply."""
        await self.client.send_json_auto_id(SUBSCRIBE)
        return await self.client.receive_json()

    async def drain(self) -> list[Any]:
        """Return every view sent so far; a ping marks the end."""
        await self.client.send_json_auto_id({"type": "ping"})
        views = []
        while (message := await self.client.receive_json())["type"] != "pong":
            views.append(message["event"])
        return views


Connect = Callable[[User], Awaitable[Viewer]]


@pytest.fixture
async def connect(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> Connect:
    """Open a WebSocket connection as a given user."""
    assert await async_setup_component(hass, "websocket_api", {})

    async def _connect(user: User) -> Viewer:
        refresh = await hass.auth.async_create_refresh_token(user, CLIENT_ID)
        return Viewer(await hass_ws_client(hass, hass.auth.async_create_access_token(refresh)))

    return _connect


async def _call(hass: HomeAssistant, service: str, **data: Any) -> None:
    await hass.services.async_call(DOMAIN, service, data, blocking=True, context=Context())
    await hass.async_block_till_done()


async def _debounce(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _open(connect: Connect, user: User) -> tuple[Viewer, dict[str, Any]]:
    viewer = await connect(user)
    assert (await viewer.subscribe())["success"]
    (view,) = await viewer.drain()
    return viewer, view


async def test_sc_73_owner_sees_own_mood_without_sharing(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SC-73, SRV-4: the own mood is there although nothing is shared; entities stay masked.
    alex, view = await _open(connect, users["a"])
    assert view["name"] == "Alex"
    assert view["mood"] is None
    assert view["default_duration"] == 15
    assert view["durations"] == [15, 30, 60, 120]
    assert view["moods"][0] == {
        "mood_id": "not_tonight",
        "name": "Not tonight",
        "emoji": "🧊",
        "image": "",
    }
    await _call(hass, "set_mood", partner="Alex", mood="not_tonight")
    view = (await alex.drain())[-1]
    mood = entry.runtime_data.data.moods[PARTNER_A]
    assert view["mood"] == {
        "mood_id": "not_tonight",
        "set_at": mood.set_at.isoformat(),
        "expires_at": mood.expires_at.isoformat(),
        "extended": False,
    }
    assert hass.states.get("select.frisky_alex_mood").state == "unknown"


async def test_sc_74_partner_gets_no_message_about_the_other(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SC-74, PRIV-10, PRIV-11: neither content nor timing of what the other partner does.
    sam, before = await _open(connect, users["b"])
    await _call(hass, "set_mood", partner="Alex", mood="yes_please")
    await _call(hass, "extend_mood", partner="Alex")
    await _call(hass, "clear_mood", partner="Alex")
    await _call(hass, "set_mood", partner="Alex", mood="not_tonight")
    assert await sam.drain() == []
    _, after = await _open(connect, users["b"])
    assert after == before
    assert after["partner_name"] == "Alex"  # known from the setup, needed for the texts
    del after["partner_name"]
    assert "Alex" not in json.dumps(after)


async def test_sc_76_single_acceptance_shows_only_in_the_own_view(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-76, MATCH-16
    for name in ("Alex", "Sam"):
        await _call(hass, "set_mood", partner=name, mood="yes_please")
    await _debounce(hass, freezer)
    alex, view_a = await _open(connect, users["a"])
    sam, view_b = await _open(connect, users["b"])
    assert view_a["outcome"] == view_b["outcome"] == "match"
    assert view_a["can_respond"] is view_b["can_respond"] is True

    await _call(hass, "respond_to_match", partner="Alex", response="accept")
    view_a = (await alex.drain())[-1]
    assert (view_a["response"], view_a["can_respond"]) == ("accepted", False)
    assert view_a["match_accepted"] is False
    (view_b,) = await sam.drain()
    assert (view_b["partner_accepted"], view_b["can_respond"]) == (True, True)
    assert view_b["match_accepted"] is False
    assert view_b["partner_name"] == "Alex"
    assert hass.states.get("binary_sensor.frisky_match_accepted").state == "off"

    await _call(hass, "respond_to_match", partner="Sam", response="accept")
    assert (await alex.drain())[-1]["match_accepted"] is True
    assert (await sam.drain())[-1]["match_accepted"] is True


async def test_sc_77_everybody_else_gets_nothing(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SC-77, SRV-5: not even administrators, unlike SRV-1.
    admin = await hass.auth.async_create_user("Admin", group_ids=[GROUP_ID_ADMIN])
    await _call(hass, "set_mood", partner="Alex", mood="surprise_me")
    for user in (users["guest"], admin):
        viewer = await connect(user)
        reply = await viewer.subscribe()
        assert reply["success"] is False
        assert reply["error"]["code"] == "not_a_partner"
        await _call(hass, "set_mood", partner="Alex", mood="yes_please")
        assert await viewer.drain() == []


async def test_sc_77_the_command_takes_no_partner(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SRV-5: whose view it is follows from the connection only.
    viewer = await connect(users["a"])
    await viewer.client.send_json_auto_id({**SUBSCRIBE, "partner": "Sam"})
    reply = await viewer.client.receive_json()
    assert reply["success"] is False
    assert reply["error"]["code"] == "invalid_format"


async def test_sc_78_statistics_need_both_consents(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-78, STAT-19
    coordinator = entry.runtime_data
    alex, view = await _open(connect, users["a"])
    assert view["statistics"] is None
    await coordinator.async_set_switch(PARTNER_A, "statistics", value=True)
    view = (await alex.drain())[-1]
    assert (view["count_matches"], view["statistics"]) == (True, None)
    await coordinator.async_set_switch(PARTNER_B, "statistics", value=True)
    empty = {"matches": 0, "accepted": 0}
    assert (await alex.drain())[-1]["statistics"] == {"last_7_days": empty, "last_30_days": empty}

    for name in ("Alex", "Sam"):
        await _call(hass, "set_mood", partner=name, mood="yes_please")
    await _debounce(hass, freezer)
    one = {"matches": 1, "accepted": 0}
    # The message announcing the match already counts it.
    view = next(v for v in await alex.drain() if v["outcome"] == "match")
    assert view["statistics"] == {"last_7_days": one, "last_30_days": one}

    await _call(hass, "clear_statistics")
    assert (await alex.drain())[-1]["statistics"]["last_7_days"] == empty
    await coordinator.async_set_switch(PARTNER_B, "statistics", value=False)
    assert (await alex.drain())[-1]["statistics"] is None


async def test_new_day_does_not_give_away_the_other_partner(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    freezer: FrozenDateTimeFactory,
) -> None:
    # PRIV-11, STAT-19: a match leaves the 7 days at midnight, not with Alex's next action.
    freezer.move_to("2026-12-21 20:00:00+00:00")
    for pid in (PARTNER_A, PARTNER_B):
        await entry.runtime_data.async_set_switch(pid, "statistics", value=True)
    for name in ("Alex", "Sam"):
        await _call(hass, "set_mood", partner=name, mood="yes_please")
    await _debounce(hass, freezer)
    await _call(hass, "clear_mood", partner="Alex")
    await _call(hass, "clear_mood", partner="Sam")
    await _debounce(hass, freezer)

    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-12-27 23:00:00+00:00")
    sam, view = await _open(connect, users["b"])
    assert view["statistics"]["last_7_days"]["matches"] == 1
    freezer.move_to("2026-12-28 00:00:01+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    (view,) = await sam.drain()
    assert view["statistics"]["last_7_days"]["matches"] == 0
    await _call(hass, "set_mood", partner="Alex", mood="surprise_me")
    assert await sam.drain() == []


async def test_sc_79_survives_reload_and_ends_with_the_entry(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SC-79, SRV-6
    alex, _ = await _open(connect, users["a"])
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    views = await alex.drain()
    assert views[0] is None
    assert views[-1]["name"] == "Alex"
    await _call(hass, "set_mood", partner="Alex", mood="surprise_me")
    assert (await alex.drain())[-1]["mood"]["mood_id"] == "surprise_me"

    # Subscribing while the entry is not loaded works; the view follows.
    assert await hass.config_entries.async_unload(entry.entry_id)
    late, view = await _open(connect, users["a"])
    assert view is None
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (await late.drain())[-1]["mood"]["mood_id"] == "surprise_me"

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert (await late.drain())[-1] is None


async def test_unsubscribe_stops_updates(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SRV-6
    viewer = await connect(users["a"])
    subscription = (await viewer.subscribe())["id"]
    await viewer.drain()
    await viewer.client.send_json_auto_id(
        {"type": "unsubscribe_events", "subscription": subscription}
    )
    assert (await viewer.client.receive_json())["success"]
    await _call(hass, "set_mood", partner="Alex", mood="surprise_me")
    assert await viewer.drain() == []


async def test_until_reset_and_settings_are_part_of_the_view(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], connect: Connect
) -> None:
    # SRV-4: everything the dialog needs.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "daily_reset_time": "04:00:00"}
    )
    await hass.async_block_till_done()
    alex, view = await _open(connect, users["a"])
    assert view["until_reset"] == entry.runtime_data.data.next_reset_at.isoformat()
    assert view["show_mood"] is False
    await entry.runtime_data.async_set_switch(PARTNER_A, "share", value=True)
    assert (await alex.drain())[-1]["show_mood"] is True


async def test_sc_88_shared_mood_is_in_the_partners_view(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-88, CARD-10, PRIV-1, PRIV-10: only while both show theirs
    coordinator = entry.runtime_data
    await coordinator.async_set_mood("partner_a", "yes_please")
    assert coordinator.own_view("partner_b")["partner_mood"] is None
    await coordinator.async_set_switch("partner_a", "share", value=True)
    assert coordinator.own_view("partner_b")["partner_mood"] is None
    await coordinator.async_set_switch("partner_b", "share", value=True)
    shared = coordinator.own_view("partner_b")["partner_mood"]
    assert shared == {"name": "Alex", "mood": None}  # LIFE-22: can still be cancelled
    await _debounce(hass, freezer)
    shared = coordinator.own_view("partner_b")["partner_mood"]
    assert shared["name"] == "Alex"
    assert (shared["mood"]["name"], shared["mood"]["emoji"]) == ("Yes please", "🔥")
    assert shared["mood"]["expires_at"] > shared["mood"]["set_at"]
    nothing = {"name": "Sam", "mood": None}
    assert coordinator.own_view("partner_a")["partner_mood"] == nothing


async def test_sc_92_command_without_a_length_keeps_the_end(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    freezer: FrozenDateTimeFactory,
) -> None:
    # LIFE-21
    alex, _ = await _open(connect, users["a"])

    async def send(**data: Any) -> dict[str, Any]:
        await alex.client.send_json_auto_id({"type": "frisky/set_own_mood", **data})
        while (reply := await alex.client.receive_json())["type"] != "result":
            pass
        assert reply["success"]
        await hass.async_block_till_done()
        await alex.drain()
        return dict(entry.runtime_data.own_view(PARTNER_A)["mood"])

    first = await send(mood="yes_please", minutes=60)
    freezer.tick(timedelta(minutes=20))
    second = await send(mood="surprise_me")
    assert (second["mood_id"], second["expires_at"]) == ("surprise_me", first["expires_at"])
    third = await send(mood="surprise_me", minutes=30)
    assert third["expires_at"] != first["expires_at"]


async def test_sc_94_withdraw_over_the_card(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    freezer: FrozenDateTimeFactory,
) -> None:
    # MATCH-19: the other card loses the check mark, nothing else happens
    for name in ("Alex", "Sam"):
        await _call(hass, "set_mood", partner=name, mood="yes_please")
    await _debounce(hass, freezer)
    alex, _ = await _open(connect, users["a"])
    sam, open_match = await _open(connect, users["b"])
    await _call(hass, "respond_to_match", partner="Alex", response="accept")
    assert (await sam.drain())[-1]["partner_accepted"] is True
    await alex.drain()
    await alex.client.send_json_auto_id({"type": "frisky/own_action", "action": "withdraw"})
    await hass.async_block_till_done()
    replies = [await alex.client.receive_json() for _ in range(2)]
    assert any(reply.get("success") for reply in replies)
    assert (await sam.drain())[-1] == open_match


@pytest.mark.parametrize(
    ("ending", "accepted"),
    [("accepted", 1), ("declined", 0), ("expired", 0), ("mood_ended", 0), ("accepted_ended", 1)],
)
async def test_sc_97_what_is_counted(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    ending: str,
    accepted: int,
) -> None:
    # STAT-19: every match counts once; "accepted" only if both said yes
    for pid in (PARTNER_A, PARTNER_B):
        await entry.runtime_data.async_set_switch(pid, "statistics", value=True)
    for name in ("Alex", "Sam"):
        await _call(hass, "set_mood", partner=name, mood="yes_please")
    await _debounce(hass, freezer)
    if ending.startswith("accepted"):
        for name in ("Alex", "Sam"):
            await _call(hass, "respond_to_match", partner=name, response="accept")
    elif ending == "declined":
        await _call(hass, "respond_to_match", partner="Alex", response="accept")
        await _call(hass, "respond_to_match", partner="Sam", response="decline")
    if ending.endswith("ended"):
        await _call(hass, "clear_mood", partner="Alex")
        await _debounce(hass, freezer)
    if ending == "expired":
        for _ in range(4):
            freezer.tick(timedelta(minutes=20))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()
    view = entry.runtime_data.own_view(PARTNER_B)
    assert view["outcome"] == ("match" if ending == "accepted" else "none")
    assert view["statistics"]["last_7_days"] == {"matches": 1, "accepted": accepted}


@pytest.mark.parametrize("answers", ["alone", "open", "confirmed"])
async def test_sc_100_expiry_seen_from_both_sides(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    notify: NotifyRecorder,
    freezer: FrozenDateTimeFactory,
    answers: str,
) -> None:
    # LIFE-5, LIFE-19, LIFE-20: a mood runs out alone, with an open and with a confirmed match
    coordinator = entry.runtime_data
    await _call(hass, "set_mood", partner="Alex", mood="yes_please", duration="01:00:00")
    if answers != "alone":
        await _call(hass, "set_mood", partner="Sam", mood="yes_please", duration="03:00:00")
    await _debounce(hass, freezer)
    if answers == "confirmed":
        for name in ("Alex", "Sam"):
            await _call(hass, "respond_to_match", partner=name, response="accept")
    end = coordinator.own_view(PARTNER_A)["mood"]["expires_at"]
    if answers != "alone":
        for pid in (PARTNER_A, PARTNER_B):
            assert coordinator.own_view(pid)["match_until"] == end
    sent = len(notify.calls)
    for before in (timedelta(minutes=30), timedelta(seconds=-1)):  # reminder, end
        freezer.move_to(datetime.fromisoformat(end) - before)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    first, second = coordinator.own_view(PARTNER_A), coordinator.own_view(PARTNER_B)
    assert first["mood"] is None
    assert (second["mood"] is None) is (answers == "alone")
    for view in (first, second):
        assert (view["outcome"], view["match_until"], view["outcome_since"]) == ("none", None, None)
        assert view["match_accepted"] is view["partner_accepted"] is view["can_respond"] is False
    # only the owner's own reminder and removals, never a message about the end
    messages = [(name, data["message"]) for name, data in notify.calls[sent:]]
    assert {m for name, m in messages if name == "mobile_app_sam"} <= {"clear_notification"}
    assert {m for _, m in messages} <= {"clear_notification", "Your mood expires soon."}
    assert ("mobile_app_sam", "clear_notification") in messages or answers == "alone"


async def test_sc_101_decline_seen_by_the_other(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    notify: NotifyRecorder,
    freezer: FrozenDateTimeFactory,
) -> None:
    # MATCH-12, MATCH-15, NOTIF-20: friendly, and no name
    for name in ("Alex", "Sam"):
        await _call(hass, "set_mood", partner=name, mood="yes_please")
    await _debounce(hass, freezer)
    await _call(hass, "respond_to_match", partner="Alex", response="accept")
    notify.reset()
    await _call(hass, "respond_to_match", partner="Sam", response="decline")
    texts = {name: data["message"] for name, data in notify.calls}
    assert texts == {
        "mobile_app_alex": "Not tonight after all 💤",
        "mobile_app_sam": "clear_notification",
    }
    first, second = (entry.runtime_data.own_view(pid) for pid in (PARTNER_A, PARTNER_B))
    assert (first["outcome"], second["outcome"]) == ("none", "none")
    assert first["mood"] is not None  # stays until it runs out
    assert second["mood"] is None


async def test_pending_choice_over_the_card(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    connect: Connect,
    notify: NotifyRecorder,
) -> None:
    # LIFE-22 to LIFE-24: seen only by the owner, cancelled or applied by the owner
    coordinator = entry.runtime_data
    for partner in (PARTNER_A, PARTNER_B):
        await coordinator.async_set_switch(partner, "share", value=True)
    alex, view = await _open(connect, users["a"])
    sam, _ = await _open(connect, users["b"])
    assert view["pending"] is None

    async def send(viewer: Viewer, **data: Any) -> dict[str, Any]:
        await viewer.client.send_json_auto_id(data)
        view = None
        while (reply := await viewer.client.receive_json())["type"] != "result":
            view = reply["event"]
        assert reply["success"]
        await hass.async_block_till_done()
        return view

    choose = {"type": "frisky/set_own_mood", "mood": "yes_please"}
    view = await send(alex, **choose)
    assert set(view["pending"]) == {"since", "until", "now"}
    assert await sam.drain() == []  # PRIV-11, although both show their mood
    view = await send(alex, type="frisky/own_pending", action="cancel")
    assert (view["mood"], view["pending"]) == (None, None)
    assert await sam.drain() == []

    await send(sam, **choose)
    await send(sam, type="frisky/own_pending", action="apply")
    await alex.drain()
    await send(alex, **choose)
    view = await send(alex, type="frisky/own_pending", action="apply")
    assert (view["pending"], view["outcome"]) == (None, "match")


@pytest.mark.usefixtures("entry")
async def test_message_about_a_choice(
    hass: HomeAssistant,
    users: dict[str, User],
    connect: Connect,
    notify: NotifyRecorder,
    freezer: FrozenDateTimeFactory,
) -> None:
    # NOTIF-25: both turn it on in their card, only the one without a mood hears of it
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    alex, view = await _open(connect, users["a"])
    sam, _ = await _open(connect, users["b"])
    assert view["choice_push"] is False
    for viewer in (alex, sam):
        await viewer.client.send_json_auto_id(
            {"type": "frisky/set_own_settings", "choice_push": True}
        )
        replies = [await viewer.client.receive_json() for _ in range(2)]
        assert next(r for r in replies if r["type"] == "event")["event"]["choice_push"] is True
    assert await alex.drain() == []  # nothing tells whether the other one turned it on
    await _call(hass, "set_mood", partner="Alex", mood="yes_please")
    assert notify.messages() == []
    await _debounce(hass, freezer)
    assert notify.calls == [
        (
            "mobile_app_sam",
            {
                "message": "Your turn: pick your mood 😊",
                "data": {"tag": f"frisky_{entry.entry_id}_outcome", "visibility": "private"},
            },
        )
    ]


async def test_duration_of_a_pending_choice_is_not_shown(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    # LIFE-22: with a shared mood, the duration must not give the choice away either
    coordinator = entry.runtime_data
    for partner in (PARTNER_A, PARTNER_B):
        await coordinator.async_set_switch(partner, "share", value=True)

    def state() -> str:
        return hass.states.get("select.frisky_alex_mood_duration").state

    assert state() == "15 min"
    await coordinator.async_set_mood(PARTNER_A, "yes_please", duration=timedelta(hours=1))
    await hass.async_block_till_done()
    assert state() == "15 min"
    await _debounce(hass, freezer)
    assert state() == "1 h"
    await coordinator.async_set_mood(PARTNER_A, "surprise_me", duration=timedelta(hours=2))
    await coordinator.async_cancel_pending(PARTNER_A)
    await hass.async_block_till_done()
    assert state() == "1 h"
