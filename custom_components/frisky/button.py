"""Accept / decline buttons per partner (MATCH-9)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PARTNER_IDS
from .coordinator import FriskyConfigEntry, FriskyCoordinator
from .core.models import Response
from .entity import FriskyEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FriskyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up response buttons."""
    coordinator = entry.runtime_data
    async_add_entities(
        ResponseButton(coordinator, key, response, pid)
        for pid in PARTNER_IDS
        for key, response in (("accept", Response.ACCEPTED), ("decline", Response.DECLINED))
    )


class ResponseButton(FriskyEntity, ButtonEntity):
    """Respond to the current match on behalf of the owning partner."""

    platform_domain = "button"

    def __init__(
        self,
        coordinator: FriskyCoordinator,
        key: str,
        response: Response,
        partner_id: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, key, partner_id)
        self._response = response

    @property  # type: ignore[misc]
    def state(self) -> None:
        """Always unknown: the time of the last press would show who answered (PRIV-13)."""
        return None

    async def _async_press_action(self) -> None:  # type: ignore[misc]
        """Press without reporting it as a state (PRIV-13)."""
        await self.async_press()

    async def async_press(self) -> None:
        """Respond."""
        self._check_owner()
        assert self.partner_id is not None  # noqa: S101
        await self.coordinator.async_respond(self.partner_id, self._response)
