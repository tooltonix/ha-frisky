"""Frisky: private mood matching for couples."""

from __future__ import annotations

import logging

from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .card import async_setup_card
from .const import DOMAIN, EVENT_MOBILE_APP_ACTION
from .coordinator import FriskyConfigEntry, FriskyCoordinator
from .notifier import parse_action_id
from .options import migrate_from_0_1_0, migrate_from_0_1_1, migrate_from_0_1_4
from .services import async_setup_services
from .websocket import async_setup_websocket

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SENSOR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)  # CFG-2


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register services, WebSocket commands, card and notification action listener once."""
    async_setup_services(hass)
    async_setup_websocket(hass)
    await async_setup_card(hass)

    async def _on_action(event: Event) -> None:
        parsed = parse_action_id(str(event.data.get("action", "")))
        if parsed is None:
            return
        entry_id, partner_id, action = parsed
        entry: FriskyConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data"):
            return
        coordinator = entry.runtime_data
        if partner_id not in coordinator.partners:
            return
        try:
            coordinator.check_owner(event.context.user_id, partner_id)  # SC-60
        except ServiceValidationError:
            _LOGGER.debug("Ignored a notification action from a user who may not use it")
            return
        await coordinator.async_handle_action(partner_id, action)

    hass.bus.async_listen(EVENT_MOBILE_APP_ACTION, _on_action)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: FriskyConfigEntry) -> bool:
    """Set up a couple from a config entry."""
    coordinator = FriskyCoordinator(hass, entry)
    await coordinator.async_load()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: FriskyConfigEntry) -> bool:
    """Bring options stored by an older version up to date (CFG-13)."""
    if entry.version > 1:
        return False
    options, language = dict(entry.options), hass.config.language
    if entry.minor_version < 4:
        options = migrate_from_0_1_0(options, language)
    if entry.minor_version < 5:
        options = migrate_from_0_1_1(options, language)
    if entry.minor_version < 6:
        options = migrate_from_0_1_4(options, language)
        hass.config_entries.async_update_entry(entry, options=options, minor_version=6)
    return True


async def _async_reload(hass: HomeAssistant, entry: FriskyConfigEntry) -> None:
    """Reload after options changed (CFG-3)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: FriskyConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: FriskyConfigEntry) -> None:
    """Delete stored data when the entry is removed (STORE-4)."""
    coordinator = FriskyCoordinator(hass, entry)
    await coordinator.async_remove_storage()
