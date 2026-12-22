"""Base entity."""

from __future__ import annotations

from collections.abc import Mapping
from typing import ClassVar, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .const import CONF_NAME, CONF_PARTNERS, DOMAIN, PARTNER_IDS
from .coordinator import FriskyCoordinator

# Keys whose entity ID differs from the translation key (unique IDs keep the key, CS-11).
OBJECT_KEYS: Final = {"accept": "accept_match", "decline": "decline_match"}


def partner_names(entry: ConfigEntry) -> dict[str, str]:
    """Display name per partner ID, as entered at setup."""
    return {pid: entry.data[CONF_PARTNERS][pid][CONF_NAME] for pid in PARTNER_IDS}


def fixed_object_id(names: Mapping[str, str], suffix: str) -> str:
    """Fixed object ID for a unique-ID suffix such as ``partner_a_mood`` or ``result`` (ENT-9).

    ``<p>`` is the partner's display name as a slug (06). The ID does not depend on the Home
    Assistant language or the device name, so the recorder and logbook exclusions for
    ``*.frisky_*`` always match (PRIV-6, PRIV-7).
    """
    for partner_id in PARTNER_IDS:
        if suffix.startswith(f"{partner_id}_"):
            key = suffix.removeprefix(f"{partner_id}_")
            key = OBJECT_KEYS.get(key, key)
            slug = slugify(names[partner_id]) or partner_id
            return f"{DOMAIN}_{slug}_{key}"
    return f"{DOMAIN}_{suffix}"


class FriskyEntity(CoordinatorEntity[FriskyCoordinator]):
    """One device per couple, hidden by default, fixed entity IDs (ENT-1, ENT-8, ENT-9)."""

    # The entity platform, e.g. "select"; every subclass sets it so the entity ID can be fixed.
    platform_domain: ClassVar[str]

    _attr_has_entity_name = True
    _attr_entity_registry_visible_default = False
    _shown_state: object = None

    def __init__(
        self, coordinator: FriskyCoordinator, key: str, partner_id: str | None = None
    ) -> None:
        """Initialize; ``partner_id`` is set for per-partner entities."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.partner_id = partner_id
        self._attr_translation_key = key
        suffix = f"{partner_id}_{key}" if partner_id else key
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"  # CS-11
        # ENT-9: the ID depends neither on the language nor on the device name.
        names = {pid: p.name for pid, p in coordinator.partners.items()}
        self.entity_id = f"{self.platform_domain}.{fixed_object_id(names, suffix)}"
        if partner_id:
            self._attr_translation_placeholders = {"partner": coordinator.partners[partner_id].name}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Remember what everybody can see from the start."""
        await super().async_added_to_hass()
        self._shown_state = self.state

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write only what changed (PRIV-13).

        Home Assistant keeps the time of every report, even of an unchanged state. It would tell
        everybody that somebody just did something.
        """
        state = self.state
        if state != self._shown_state:
            self._shown_state = state
            self.async_write_ha_state()

    def _check_owner(self) -> None:
        """Apply the ownership rule to entity actions (ENT-7)."""
        assert self.partner_id is not None  # noqa: S101 - only per-partner entities call this
        self.coordinator.check_owner(
            self._context.user_id if self._context else None, self.partner_id
        )
