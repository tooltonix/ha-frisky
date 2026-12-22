"""Service actions (06-entities-and-services §2)."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .coordinator import FriskyCoordinator
from .core.models import Response
from .schema import vol

ATTR_ENTRY = "config_entry_id"
ATTR_PARTNER = "partner"
ATTR_MOOD = "mood"
ATTR_DURATION = "duration"
ATTR_UNTIL_RESET = "until_reset"
ATTR_RESPONSE = "response"
ATTR_FROM = "from"
ATTR_TO = "to"
ATTR_INCLUDE_ENTRIES = "include_entries"

_BASE: dict[vol.Marker, Any] = {vol.Optional(ATTR_ENTRY): cv.string}
_PARTNER = {**_BASE, vol.Required(ATTR_PARTNER): cv.string}

SET_MOOD_SCHEMA = vol.Schema(
    {
        **_PARTNER,
        vol.Required(ATTR_MOOD): cv.string,
        vol.Exclusive(ATTR_DURATION, "length"): cv.positive_time_period,
        vol.Exclusive(ATTR_UNTIL_RESET, "length"): cv.boolean,
    }
)
CLEAR_MOOD_SCHEMA = vol.Schema(_PARTNER)
EXTEND_MOOD_SCHEMA = vol.Schema({**_PARTNER, vol.Optional(ATTR_DURATION): cv.positive_time_period})
RESPOND_SCHEMA = vol.Schema(
    {**_PARTNER, vol.Required(ATTR_RESPONSE): vol.In(["accept", "decline"])}
)
GET_STATISTICS_SCHEMA = vol.Schema(
    {
        **_BASE,
        vol.Optional(ATTR_FROM): cv.date,
        vol.Optional(ATTR_TO): cv.date,
        vol.Optional(ATTR_INCLUDE_ENTRIES, default=True): cv.boolean,
    }
)
CLEAR_STATISTICS_SCHEMA = vol.Schema(_BASE)


def _coordinator(hass: HomeAssistant, call: ServiceCall) -> FriskyCoordinator:
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
        and (ATTR_ENTRY not in call.data or e.entry_id == call.data[ATTR_ENTRY])
    ]
    if len(entries) != 1:
        key = "not_loaded" if not entries else "entry_required"
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key=key)
    coordinator: FriskyCoordinator = entries[0].runtime_data
    return coordinator


async def _partner(coordinator: FriskyCoordinator, call: ServiceCall) -> str:
    partner_id = coordinator.resolve_partner(call.data[ATTR_PARTNER])
    await coordinator.async_check_owner(call.context.user_id, partner_id)  # SRV-1, SC-60
    return partner_id


def async_setup_services(hass: HomeAssistant) -> None:
    """Register all service actions."""

    async def set_mood(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        await coordinator.async_set_mood(
            await _partner(coordinator, call),
            call.data[ATTR_MOOD],
            duration=call.data.get(ATTR_DURATION),
            until_reset=call.data.get(ATTR_UNTIL_RESET, False),
        )

    async def clear_mood(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        await coordinator.async_clear_mood(await _partner(coordinator, call))

    async def extend_mood(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        await coordinator.async_extend(
            await _partner(coordinator, call), call.data.get(ATTR_DURATION)
        )

    async def respond(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        response = Response.ACCEPTED if call.data[ATTR_RESPONSE] == "accept" else Response.DECLINED
        await coordinator.async_respond(await _partner(coordinator, call), response)

    async def get_statistics(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        coordinator.check_statistics_access(call.context.user_id)
        result: dict[str, Any] = coordinator.statistics(
            call.data.get(ATTR_FROM),
            call.data.get(ATTR_TO),
            include_entries=call.data[ATTR_INCLUDE_ENTRIES],
        )
        return result

    async def clear_statistics(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        coordinator.check_statistics_access(call.context.user_id)
        coordinator.async_clear_statistics()

    hass.services.async_register(DOMAIN, "set_mood", set_mood, SET_MOOD_SCHEMA)
    hass.services.async_register(DOMAIN, "clear_mood", clear_mood, CLEAR_MOOD_SCHEMA)
    hass.services.async_register(DOMAIN, "extend_mood", extend_mood, EXTEND_MOOD_SCHEMA)
    hass.services.async_register(DOMAIN, "respond_to_match", respond, RESPOND_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        "get_statistics",
        get_statistics,
        GET_STATISTICS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, "clear_statistics", clear_statistics, CLEAR_STATISTICS_SCHEMA
    )
