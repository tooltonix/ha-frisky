"""The dashboard card and the commands it sends (CARD-1, SRV-7, SRV-8, NOTIF-22)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.auth.models import User
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import Event, HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import (
    CLIENT_ID,
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.frisky.const import DOMAIN, PARTNER_A, PARTNER_B

from .conftest import NotifyRecorder

SET_MOOD = "frisky/set_own_mood"
ACTION = "frisky/own_action"
SETTINGS = "frisky/set_own_settings"


class Sender:
    """Sends commands as a given user."""

    def __init__(self, hass: HomeAssistant, factory: WebSocketGenerator) -> None:
        self._hass = hass
        self._factory = factory
        self._clients: dict[str, Any] = {}

    async def __call__(self, user: User, **message: Any) -> dict[str, Any]:
        if user.id not in self._clients:
            refresh = await self._hass.auth.async_create_refresh_token(user, CLIENT_ID)
            token = self._hass.auth.async_create_access_token(refresh)
            self._clients[user.id] = await self._factory(self._hass, token)
        await self._clients[user.id].send_json_auto_id(message)
        reply: dict[str, Any] = await self._clients[user.id].receive_json()
        await self._hass.async_block_till_done()
        return reply


@pytest.fixture
async def send(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> Sender:
    """Send WebSocket commands."""
    assert await async_setup_component(hass, "websocket_api", {})
    return Sender(hass, hass_ws_client)


async def test_sc_80_card_needs_no_resource(
    hass: HomeAssistant, entry: MockConfigEntry, hass_client_no_auth: ClientSessionGenerator
) -> None:
    # SC-80, CARD-1
    client = await hass_client_no_auth()
    urls = sorted(hass.data[DATA_EXTRA_MODULE_URL].urls)
    for url, name, text in zip(
        urls,
        ("frisky-card.js", "options-dialog.js"),  # CFG-12
        ("customElements.define", "dialog-data-entry-flow"),
        strict=True,
    ):
        assert url.startswith(f"/frisky/{name}?v=")
        response = await client.get(url)
        assert response.status == 200
        assert text in await response.text()


async def test_sc_81_own_commands(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    users: dict[str, User],
    send: Sender,
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-81, SRV-7, SRV-8: everything the card does, without a service call to be recorded.
    calls: list[Event] = []
    hass.bus.async_listen(EVENT_CALL_SERVICE, calls.append)
    coordinator = entry.runtime_data

    assert (await send(users["a"], type=SET_MOOD, mood="yes_please", minutes=60))["success"]
    mood = coordinator.data.moods[PARTNER_A]
    assert mood.expires_at - mood.set_at == timedelta(hours=1)
    assert coordinator.data.moods[PARTNER_B] is None
    assert (await send(users["b"], type=SET_MOOD, mood="surprise_me"))["success"]
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert coordinator.outcome == "match"
    for user in (users["a"], users["b"]):
        assert (await send(user, type=ACTION, action="accept"))["success"]
    assert coordinator.match_accepted

    assert (await send(users["a"], type=SETTINGS, show_mood=True))["success"]
    assert (await send(users["a"], type=SETTINGS, count_matches=True))["success"]
    assert coordinator.switches[PARTNER_A] == {
        "share": True,
        "statistics": True,
        "choice_push": False,
    }
    assert coordinator.switches[PARTNER_B] == {
        "share": False,
        "statistics": False,
        "choice_push": False,
    }
    assert (await send(users["a"], type=SET_MOOD, mood=None))["success"]
    assert coordinator.data.moods[PARTNER_A] is None

    assert [e for e in calls if e.data["domain"] != "notify"] == []


async def test_sc_81_until_reset(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], send: Sender
) -> None:
    # LIFE-7
    message = {"type": SET_MOOD, "mood": "surprise_me", "until_reset": True}
    reply = await send(users["a"], **message)
    assert reply["error"]["translation_key"] == "no_reset_time"
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "daily_reset_time": "04:00:00"}
    )
    await hass.async_block_till_done()
    assert (await send(users["a"], **message))["success"]
    data = entry.runtime_data.data
    assert data.moods[PARTNER_A].expires_at == data.next_reset_at


async def test_sc_81_nobody_else(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], send: Sender
) -> None:
    # SRV-7: only the signed-in partner, not even administrators.
    admin = await hass.auth.async_create_user("Admin", group_ids=[GROUP_ID_ADMIN])
    before = entry.runtime_data.data
    messages: list[dict[str, Any]] = [
        {"type": SET_MOOD, "mood": "surprise_me"},
        {"type": ACTION, "action": "accept"},
        {"type": SETTINGS, "show_mood": True},
    ]
    for message in messages:
        for user in (users["guest"], admin):
            assert (await send(user, **message))["error"]["code"] == "not_a_partner"
        # no way to name the other partner
        reply = await send(users["a"], **message, partner="Sam")
        assert reply["error"]["code"] == "invalid_format"
    assert entry.runtime_data.data == before
    assert not any(any(flags.values()) for flags in entry.runtime_data.switches.values())


async def test_sc_81_invalid_input(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], send: Sender
) -> None:
    # SRV-2
    reply = await send(users["a"], type=SET_MOOD, mood="nonsense")
    assert reply["error"]["translation_key"] == "unknown_mood"
    for wrong in ({"minutes": 5}, {"minutes": 1441}, {"minutes": 30, "until_reset": True}):
        reply = await send(users["a"], type=SET_MOOD, mood="surprise_me", **wrong)
        assert reply["error"]["code"] == "invalid_format"
    reply = await send(users["a"], type=ACTION, action="extend")
    assert reply["error"]["code"] == "invalid_format"
    assert await hass.config_entries.async_unload(entry.entry_id)
    reply = await send(users["a"], type=SET_MOOD, mood="surprise_me")
    assert reply["error"]["code"] == "not_loaded"


async def test_sc_86_tapping_a_notification_opens_the_page(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    notify: NotifyRecorder,
    freezer: FrozenDateTimeFactory,
) -> None:
    # SC-86, NOTIF-22
    async def _both(service: str, **data: str) -> None:
        for name in ("Alex", "Sam"):
            await hass.services.async_call(
                DOMAIN, service, {"partner": name, **data}, blocking=True
            )
        freezer.tick(timedelta(seconds=61))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    async def _match() -> dict[str, Any]:
        await _both("set_mood", mood="yes_please")
        data: dict[str, Any] = notify.calls[-1][1]["data"]
        return data

    assert not {"url", "clickAction"} & set(await _match())  # nothing chosen: as before
    await _both("clear_mood")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "dashboard_path": "/dashboard-us/mood"}
    )
    await hass.async_block_till_done()
    data = await _match()
    assert data["url"] == data["clickAction"] == "/dashboard-us/mood"
