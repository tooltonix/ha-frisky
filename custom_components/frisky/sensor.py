"""Result and expiry sensors (06 §1)."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PARTNER_IDS
from .coordinator import FriskyConfigEntry
from .core.models import Outcome
from .entity import FriskyEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FriskyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            ResultSensor(coordinator, "result"),
            *(ExpirySensor(coordinator, "mood_expires", pid) for pid in PARTNER_IDS),
        ]
    )


class ResultSensor(FriskyEntity, SensorEntity):
    """The shared result; never masked."""

    platform_domain = "sensor"

    _attr_device_class = SensorDeviceClass.ENUM

    @property
    def options(self) -> list[str]:
        """Possible results."""
        return [o.value for o in Outcome]

    @property
    def native_value(self) -> str:
        """Current outcome."""
        return self.coordinator.outcome.value


class ExpirySensor(FriskyEntity, SensorEntity):
    """When a partner's mood expires; masked like the mood."""

    platform_domain = "sensor"

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Masked expiry."""
        assert self.partner_id is not None  # noqa: S101
        return self.coordinator.visible_expiry(self.partner_id)
