"""Turns core notification effects into Home Assistant notify service calls (05-notifications)."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import ACTION_PREFIX, CLEAR_NOTIFICATION, DOMAIN
from .core.defaults import match_count
from .core.messages import format_message
from .core.models import Action, NotificationType

_LOGGER = logging.getLogger(__name__)

_SELF_TYPES = frozenset({NotificationType.EXPIRY_REMINDER, NotificationType.SELF_CONFIRMATION})


def action_id(entry_id: str, partner_id: str, action: Action) -> str:
    """Build an actionable-notification identifier (NOTIF-8, MATCH-9)."""
    return f"{ACTION_PREFIX}|{entry_id}|{partner_id}|{action.value}"


def parse_action_id(value: str) -> tuple[str, str, Action] | None:
    """Parse an identifier built by :func:`action_id`; ``None`` if it is not ours."""
    parts = value.split("|")
    if len(parts) != 4 or parts[0] != ACTION_PREFIX:
        return None
    try:
        return parts[1], parts[2], Action(parts[3])
    except ValueError:
        return None


class Notifier:
    """Sends and removes notifications for one couple."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        services: Mapping[str, str],
        messages: Mapping[str, str],
        action_labels: Mapping[str, str],
        *,
        language: str,
        dashboard_path: str = "",
    ) -> None:
        """Create a notifier; ``services`` maps partner IDs to ``notify.<service>``."""
        self._hass = hass
        self._entry_id = entry_id
        self._services = dict(services)
        self._messages = dict(messages)
        self._labels = dict(action_labels)
        self._language = language
        self._dashboard_path = dashboard_path

    def _tag(self, partner_id: str, type_: NotificationType | None) -> str:
        if type_ in _SELF_TYPES:
            return f"{DOMAIN}_{self._entry_id}_{partner_id}_self"
        return f"{DOMAIN}_{self._entry_id}_outcome"  # NOTIF-9

    async def _call(self, partner_id: str, payload: dict[str, Any]) -> None:
        domain, _, service = self._services[partner_id].partition(".")
        try:
            await self._hass.services.async_call(domain, service, payload, blocking=True)
        except (HomeAssistantError, KeyError, ValueError) as err:
            # NOTIF-3: log without any mood data and carry on.
            _LOGGER.warning("Notification to %s failed: %s", partner_id, type(err).__name__)

    async def async_send(
        self,
        partner_id: str,
        type_: NotificationType,
        actions: tuple[Action, ...] = (),
        data: Mapping[str, str] | None = None,
    ) -> None:
        """Send a notification. The title stays empty by default (NOTIF-11)."""
        template = self._messages.get(type_.value, type_.value)
        values = dict(data or {})
        if "count" in values:  # I18N-12
            values["matches"] = format_message(match_count(self._language), values, self._language)
        message = format_message(template, values, self._language)
        extra: dict[str, Any] = {"tag": self._tag(partner_id, type_), "visibility": "private"}
        if self._dashboard_path:  # NOTIF-22: Android and iOS use different keys
            extra["clickAction"] = extra["url"] = self._dashboard_path
        if actions:
            extra["actions"] = [
                {
                    "action": action_id(self._entry_id, partner_id, action),
                    "title": self._labels.get(action.value, action.value),
                }
                for action in actions
            ]
        await self._call(partner_id, {"message": message, "data": extra})

    async def async_remove(self, partner_id: str) -> None:
        """Remove the outcome notification from the device (NOTIF-21)."""
        await self._call(
            partner_id,
            {"message": CLEAR_NOTIFICATION, "data": {"tag": self._tag(partner_id, None)}},
        )
