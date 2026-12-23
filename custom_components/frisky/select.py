"""Selects per partner: mood, duration and the two opt-ins (06 §1, ENT-10)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, PARTNER_IDS, STATE_HIDDEN, STATE_NOT_SET
from .coordinator import (
    SWITCH_SHARE,
    SWITCH_STATISTICS,
    FriskyConfigEntry,
    FriskyCoordinator,
)
from .entity import FriskyEntity

PARALLEL_UPDATES = 0

OPTION_OFF = "off"
OPTION_ON = "on"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FriskyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the selects."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(MoodSelect(coordinator, "mood", pid) for pid in PARTNER_IDS),
            *(DurationSelect(coordinator, "mood_duration", pid) for pid in PARTNER_IDS),
            *(
                OptInSelect(coordinator, key, kind, pid)
                for pid in PARTNER_IDS
                for key, kind in (("show_mood", SWITCH_SHARE), ("count_matches", SWITCH_STATISTICS))
            ),
        ]
    )


class MoodSelect(FriskyEntity, SelectEntity):
    """Sets a partner's mood; unknown to everybody unless shared (PRIV-1, ENT-3)."""

    platform_domain = "select"

    @property
    def options(self) -> list[str]:
        """All mood labels plus ``not_set``."""
        return self.coordinator.mood_options()

    @property
    def current_option(self) -> str | None:
        """Masked mood; ``None`` (unknown) while hidden, so it is no selectable option."""
        assert self.partner_id is not None  # noqa: S101
        mood = self.coordinator.visible_mood(self.partner_id)
        return None if mood == STATE_HIDDEN else mood

    async def async_select_option(self, option: str) -> None:
        """Set or clear the mood using the chosen duration (ENT-4)."""
        self._check_owner()
        assert self.partner_id is not None  # noqa: S101
        if option == STATE_NOT_SET:
            await self.coordinator.async_clear_mood(self.partner_id)
            return
        mood_id = self.coordinator.mood_id_for_label(option)
        if mood_id is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_mood")
        await self.coordinator.async_set_mood_with_preset(self.partner_id, mood_id)


class DurationSelect(FriskyEntity, SelectEntity):
    """How long the running mood, or the next one, lasts (LIFE-3)."""

    platform_domain = "select"

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def options(self) -> list[str]:
        """Duration presets."""
        assert self.partner_id is not None  # noqa: S101
        return self.coordinator.duration_options(self.partner_id)

    @property
    def current_option(self) -> str | None:
        """Chosen preset; masked like the mood, because it changes when a mood is set (PRIV-1)."""
        assert self.partner_id is not None  # noqa: S101
        if not self.coordinator.shows_mood(self.partner_id):
            return None
        return self.coordinator.visible_duration(self.partner_id)

    async def async_select_option(self, option: str) -> None:
        """Choose a preset; only the owning partner may (ENT-7)."""
        self._check_owner()
        assert self.partner_id is not None  # noqa: S101
        await self.coordinator.async_set_duration(self.partner_id, option)


class OptInSelect(FriskyEntity, SelectEntity):
    """A partner's own opt-in as ``off``/``on`` (STAT-2, ENT-7).

    A select instead of a switch: voice bridges such as Emulated Hue expose every switch by
    default and ignore hidden entities, so a partner's setting would show up in Alexa (ENT-10).
    """

    platform_domain = "select"

    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = [OPTION_OFF, OPTION_ON]  # noqa: RUF012 - Home Assistant attribute convention

    def __init__(
        self, coordinator: FriskyCoordinator, key: str, kind: str, partner_id: str
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, key, partner_id)
        self._kind = kind

    @property
    def current_option(self) -> str:
        """Current setting."""
        assert self.partner_id is not None  # noqa: S101
        return OPTION_ON if self.coordinator.switches[self.partner_id][self._kind] else OPTION_OFF

    async def async_select_option(self, option: str) -> None:
        """Opt in or out; only the owning partner may (ENT-7)."""
        self._check_owner()
        assert self.partner_id is not None  # noqa: S101
        await self.coordinator.async_set_switch(
            self.partner_id, self._kind, value=option == OPTION_ON
        )
