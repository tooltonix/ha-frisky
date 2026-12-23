"""WebSocket commands for the signed-in partner: own view and own actions (06 §5, SRV-4 … SRV-8)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import async_response, websocket_command
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import CONF_PARTNERS, CONF_USER_ID, DOMAIN, PARTNER_IDS
from .coordinator import (
    SWITCH_CHOICE,
    SWITCH_SHARE,
    SWITCH_STATISTICS,
    FriskyConfigEntry,
    FriskyCoordinator,
)
from .core.models import Action
from .schema import vol

ERR_NOT_A_PARTNER = "not_a_partner"
ERR_NOT_LOADED = "not_loaded"

_NOTHING_SENT = object()


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    async_register_command(hass, subscribe_own)
    async_register_command(hass, set_own_mood)
    async_register_command(hass, own_action)
    async_register_command(hass, own_pending)
    async_register_command(hass, set_own_settings)


@callback
@websocket_command({"type": "frisky/subscribe_own"})
def subscribe_own(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Send the own view now and after every change.

    Whose view it is follows from the signed-in user only. There is no parameter to ask for
    somebody else, and no exception for administrators (SRV-5).
    """
    if _find(hass, connection.user.id) is None:
        connection.send_error(msg["id"], ERR_NOT_A_PARTNER, "Only the two of you can see this.")
        return
    subscription = _Subscription(hass, connection, msg["id"])
    connection.subscriptions[msg["id"]] = subscription.async_stop
    connection.send_result(msg["id"])
    subscription.async_start()


def _own(
    hass: HomeAssistant, connection: ActiveConnection, msg_id: int
) -> tuple[FriskyCoordinator, str] | None:
    """Return the caller's coordinator and partner ID, or answer with an error (SRV-7)."""
    found = _find(hass, connection.user.id)
    if found is None:
        connection.send_error(msg_id, ERR_NOT_A_PARTNER, "Only the two of you can do this.")
        return None
    entry, partner_id = found
    if entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg_id, ERR_NOT_LOADED, "Frisky is not loaded.")
        return None
    return entry.runtime_data, partner_id


# SRV-7: the commands act for the signed-in user only, like the subscription. They exist next to the
# services because Home Assistant records service calls, including the mood in them (SRV-8).


@websocket_command(
    {
        "type": "frisky/set_own_mood",
        vol.Required("mood"): vol.Any(str, None),
        vol.Exclusive("minutes", "length"): vol.All(int, vol.Range(min=15, max=24 * 60)),
        vol.Exclusive("until_reset", "length"): bool,
    }
)
@async_response
async def set_own_mood(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Set the own mood, or clear it with ``null``."""
    if (own := _own(hass, connection, msg["id"])) is None:
        return
    coordinator, partner_id = own
    if msg["mood"] is None:
        await coordinator.async_clear_mood(partner_id)
    else:
        minutes, until_reset = msg.get("minutes"), msg.get("until_reset", False)
        await coordinator.async_set_mood(
            partner_id,
            msg["mood"],
            duration=timedelta(minutes=minutes) if minutes else None,
            until_reset=until_reset,
            keep_end=minutes is None and not until_reset,  # LIFE-21
        )
    connection.send_result(msg["id"])


@websocket_command(
    {
        "type": "frisky/own_action",
        vol.Required("action"): vol.All(
            vol.In([Action.ACCEPT.value, Action.DECLINE.value, Action.WITHDRAW.value]),
            vol.Coerce(Action),
        ),
    }
)
@async_response
async def own_action(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Answer a match like the buttons of a notification, or take the answer back."""
    if (own := _own(hass, connection, msg["id"])) is None:
        return
    coordinator, partner_id = own
    await coordinator.async_handle_action(partner_id, msg["action"])
    connection.send_result(msg["id"])


@websocket_command(
    {
        "type": "frisky/own_pending",
        vol.Required("action"): vol.In(["apply", "cancel"]),
    }
)
@async_response
async def own_pending(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Apply the mood just picked at once, or take it back (LIFE-23, LIFE-24)."""
    if (own := _own(hass, connection, msg["id"])) is None:
        return
    coordinator, partner_id = own
    if msg["action"] == "apply":
        await coordinator.async_apply_pending(partner_id)
    else:
        await coordinator.async_cancel_pending(partner_id)
    connection.send_result(msg["id"])


@websocket_command(
    {
        "type": "frisky/set_own_settings",
        vol.Optional("show_mood"): bool,
        vol.Optional("count_matches"): bool,
        vol.Optional("choice_push"): bool,
    }
)
@async_response
async def set_own_settings(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change the own settings."""
    if (own := _own(hass, connection, msg["id"])) is None:
        return
    coordinator, partner_id = own
    for key, kind in (
        ("show_mood", SWITCH_SHARE),
        ("count_matches", SWITCH_STATISTICS),
        ("choice_push", SWITCH_CHOICE),
    ):
        if key in msg:
            await coordinator.async_set_switch(partner_id, kind, value=msg[key])
    connection.send_result(msg["id"])


def _find(hass: HomeAssistant, user_id: str) -> tuple[FriskyConfigEntry, str] | None:
    """Return the entry and partner ID of a user; the entry may not be loaded (yet)."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        for partner_id in PARTNER_IDS:
            if entry.data[CONF_PARTNERS][partner_id][CONF_USER_ID] == user_id:
                return entry, partner_id
    return None


class _Subscription:
    """Follows the coordinator across reloads (SRV-6)."""

    def __init__(self, hass: HomeAssistant, connection: ActiveConnection, msg_id: int) -> None:
        self._hass = hass
        self._connection = connection
        self._msg_id = msg_id
        self._last: object = _NOTHING_SENT
        self._coordinator: FriskyCoordinator | None = None
        self._unsub_coordinator: CALLBACK_TYPE | None = None
        self._unsub_entries: CALLBACK_TYPE | None = None
        self._unsub_midnight: CALLBACK_TYPE | None = None

    @callback
    def async_start(self) -> None:
        """Listen and send the first view."""
        self._unsub_entries = async_dispatcher_connect(
            self._hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._entry_changed
        )
        # Counts depend on the date. Without this, the new numbers would go out together with the
        # other partner's next action and give it away (PRIV-11).
        self._unsub_midnight = async_track_time_change(
            self._hass, self._new_day, hour=0, minute=0, second=0
        )
        self._update()

    @callback
    def _new_day(self, _now: datetime) -> None:
        self._update()

    @callback
    def async_stop(self) -> None:
        """Stop listening."""
        if self._unsub_entries:
            self._unsub_entries()
            self._unsub_entries = None
        if self._unsub_midnight:
            self._unsub_midnight()
            self._unsub_midnight = None
        self._follow(None)

    @callback
    def _entry_changed(self, _change: ConfigEntryChange, entry: FriskyConfigEntry) -> None:
        if entry.domain == DOMAIN:
            self._update()

    @callback
    def _follow(self, coordinator: FriskyCoordinator | None) -> None:
        if coordinator is self._coordinator:
            return
        if self._unsub_coordinator:
            self._unsub_coordinator()
            self._unsub_coordinator = None
        self._coordinator = coordinator
        if coordinator is not None:
            self._unsub_coordinator = coordinator.async_add_listener(self._update)

    @callback
    def _update(self) -> None:
        """Send the view if it changed; ``None`` while there is nothing to show."""
        view: dict[str, Any] | None = None
        coordinator: FriskyCoordinator | None = None
        found = _find(self._hass, self._connection.user.id)
        if found is not None and found[0].state is ConfigEntryState.LOADED:
            entry, partner_id = found
            coordinator = entry.runtime_data
            view = coordinator.own_view(partner_id)
        self._follow(coordinator)
        if view == self._last:
            return  # PRIV-11: even an identical message would tell that the other did something
        self._last = view
        if view is not None and view["pending"] is not None:
            # Lets the card count down right on a phone whose clock is off. Added after the
            # comparison, so it never causes a message of its own.
            now = dt_util.utcnow().isoformat()
            view = {**view, "pending": {**view["pending"], "now": now}}
        self._connection.send_message(event_message(self._msg_id, view))
