"""Match binary sensors (06 §1)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FriskyConfigEntry
from .core.models import Outcome
from .entity import FriskyEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FriskyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [MatchSensor(coordinator, "match"), AcceptedSensor(coordinator, "match_accepted")]
    )


class MatchSensor(FriskyEntity, BinarySensorEntity):
    """On while the result is a match."""

    platform_domain = "binary_sensor"

    @property
    def is_on(self) -> bool:
        """Match active."""
        return self.coordinator.outcome is Outcome.MATCH


class AcceptedSensor(FriskyEntity, BinarySensorEntity):
    """On while the current match is accepted by both (MATCH-11)."""

    platform_domain = "binary_sensor"

    @property
    def is_on(self) -> bool:
        """Match accepted."""
        return self.coordinator.match_accepted
