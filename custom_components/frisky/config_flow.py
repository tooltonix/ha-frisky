"""Config and options flow (08-configuration-flow)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
import re
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

from .const import (
    CONF_NAME,
    CONF_NOTIFY_SERVICE,
    CONF_PARTNERS,
    CONF_USER_ID,
    DOMAIN,
    OPT_CLEAR_AFTER_MATCH,
    OPT_DAILY_RESET,
    OPT_DASHBOARD_PATH,
    OPT_DEBOUNCE,
    OPT_DURATION_PRESETS,
    OPT_EXPIRY_REMINDER,
    OPT_LANGUAGE,
    OPT_MATCH_HOLD,
    OPT_MESSAGES,
    OPT_MOODS,
    OPT_PARTNER_SETTINGS,
    OPT_RECIPROCAL,
    OPT_RETENTION,
    OPT_SUMMARY,
    OPT_SUMMARY_TIME,
    P_DEFAULT_DURATION,
    P_QUIET_HOURS,
    P_SELF_CONFIRMATION,
    PARTNER_A,
    PARTNER_B,
    PARTNER_IDS,
)
from .core.defaults import MESSAGE_PLACEHOLDERS
from .core.messages import is_valid
from .core.models import Mood, NotificationType
from .core.rules import BUILT_IN_MOODS, ONLY_WITH_ITSELF, RuleError, normalize_moods
from .options import default_options, default_partner_options, moods_from_options, moods_to_options
from .schema import vol

# Hyphens never occur in the ID of a mood, so these cannot collide with one
ADD_MOOD = "add-mood"
BACK_TO_MENU = "back-to-menu"
MOBILE_APP = "mobile_app"
# Visible to the whole household, all devices at once, or useless without a target entity (CFG-10)
UNSUITABLE_NOTIFY = {"persistent_notification", "notify", "send_message"}
WATCH = re.compile(r"\bwatch\d*\b|\bSM-R\d{3}", re.IGNORECASE)  # SM-R: Samsung's watches
QUIET_WINDOWS = 3
PARTNER_FIELDS = (CONF_NAME, CONF_NOTIFY_SERVICE)
DASHBOARD_PATH = re.compile(r"/(?!/)\S*")  # a page of this Home Assistant only (NOTIF-22)
# Empty, or a picture in the www folder: never an address outside this Home Assistant (MOOD-10)
MOOD_IMAGE = re.compile(r"(/local/(?!.*\.\.)[\w./-]+\.(svg|png|webp|jpe?g|gif))?", re.IGNORECASE)
_WEEKDAYS = [str(d) for d in range(7)]


def _number(minimum: int, maximum: int, step: int = 1) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=minimum, max=maximum, step=step, mode=NumberSelectorMode.BOX)
    )


def _select(
    options: list[SelectOptionDict] | list[str], *, multiple: bool = False
) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=options, multiple=multiple, mode=SelectSelectorMode.DROPDOWN)
    )


@dataclass(frozen=True, slots=True)
class _Device:
    """Something that can receive notifications."""

    target: str  # notify.<service>
    label: str
    owner: str | None = None  # Home Assistant user, if known
    is_app: bool = False


async def _devices(hass: HomeAssistant) -> list[_Device]:
    """Devices with the app by name, then everything else, marked as unknown (CFG-10)."""
    services = set(hass.services.async_services_for_domain("notify")) - UNSUITABLE_NOTIFY
    registry = dr.async_get(hass)
    apps: dict[str, _Device] = {}
    for entry in hass.config_entries.async_entries(MOBILE_APP):
        name = entry.data.get("device_name")
        # The same name the notify platform of mobile_app gives its service
        service = slugify(f"{MOBILE_APP}_{name}")
        if not name or service not in services:
            continue
        if WATCH.search(f"{name} {entry.data.get('model', '')}"):
            services.discard(service)
            continue
        devices = dr.async_entries_for_config_entry(registry, entry.entry_id)
        label = next((d.name_by_user for d in devices if d.name_by_user), name)
        user = await hass.auth.async_get_user(entry.data.get("user_id", ""))
        if user is not None and user.name:
            label = f"{label} ({user.name})"
        apps[service] = _Device(f"notify.{service}", label, user.id if user else None, is_app=True)
    labels = [device.label for device in apps.values()]
    named = [
        device
        if labels.count(device.label) == 1
        else replace(device, label=f"{device.label} - {service}")
        for service, device in sorted(apps.items(), key=lambda item: item[1].label.casefold())
    ]
    texts = await async_get_translations(hass, hass.config.language, "common", [DOMAIN])
    unknown = texts.get(f"component.{DOMAIN}.common.not_a_known_phone", "{name}")
    return named + [
        _Device(f"notify.{service}", unknown.replace("{name}", f"notify.{service}"))
        for service in sorted(services - set(apps))
    ]


def _phone_field(
    key: str, devices: Iterable[_Device], user_id: str, *, current: str | None, taken: str | None
) -> tuple[vol.Marker, SelectSelector]:
    """Ask for the phone of one person (CFG-10, CFG-15).

    Phones of other people are left out. The field is optional for the form only: for a required
    one the frontend picks the first choice by itself. The flow checks that it is filled.
    """
    choices = [
        d
        for d in devices
        if d.target == current or (d.target != taken and d.owner in (None, user_id))
    ]
    own = [d.target for d in choices if d.is_app and d.owner == user_id]
    suggested = current if any(d.target == current for d in choices) else None
    if suggested is None and len(own) == 1:
        suggested = own[0]
    return (
        vol.Optional(key, description={"suggested_value": suggested}),
        _select([SelectOptionDict(value=d.target, label=d.label) for d in choices]),
    )


def _same_name(first: str, second: str) -> bool:
    """Whether two names would end up in the same entity IDs or confuse the services."""
    return first.casefold() == second.casefold() or slugify(first) == slugify(second)


class FriskyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a couple."""

    VERSION = 1
    MINOR_VERSION = 5

    def __init__(self) -> None:
        """Initialize."""
        self._partners: dict[str, dict[str, str]] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start with partner A."""
        return await self.async_step_partner_a()

    async def async_step_partner_a(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name and user of partner A."""
        return await self._person(PARTNER_A, user_input)

    async def async_step_partner_b(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name and user of partner B."""
        return await self._person(PARTNER_B, user_input)

    async def async_step_partner_a_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Phone of partner A."""
        return await self._phone(PARTNER_A, user_input)

    async def async_step_partner_b_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Phone of partner B."""
        return await self._phone(PARTNER_B, user_input)

    def _other(self, partner_id: str) -> dict[str, str]:
        return self._partners.get(PARTNER_B if partner_id == PARTNER_A else PARTNER_A, {})

    async def _users(self) -> dict[str, str]:
        return {
            user.id: user.name or user.id
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated
        }

    async def _person(self, partner_id: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        """Ask who this is; the phone follows on its own page, because it depends on the user."""
        other = self._other(partner_id)
        known = self._partners.get(partner_id, {})
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            user_id = user_input.get(CONF_USER_ID)
            if not name:
                errors[CONF_NAME] = "name_missing"
            elif other and _same_name(name, other[CONF_NAME]):
                errors[CONF_NAME] = "same_name"
            if not user_id:
                errors[CONF_USER_ID] = "user_missing"
            elif user_id == other.get(CONF_USER_ID):
                errors[CONF_USER_ID] = "same_user"
            if not errors:
                if user_id != known.get(CONF_USER_ID):
                    known = {}  # the phone belonged to somebody else
                self._partners[partner_id] = {**known, CONF_NAME: name, CONF_USER_ID: str(user_id)}
                return await self._phone(partner_id, None)
        users = await self._users()
        users.pop(other.get(CONF_USER_ID, ""), None)
        shown = known if user_input is None else user_input
        user_id = shown.get(CONF_USER_ID)
        if user_id not in users:
            user_id = next(iter(users)) if len(users) == 1 else None
        return self.async_show_form(
            step_id=partner_id,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=shown.get(CONF_NAME, "")): TextSelector(),
                    # Optional for the same reason as the phone, see _phone_field
                    vol.Optional(CONF_USER_ID, description={"suggested_value": user_id}): _select(
                        [SelectOptionDict(value=key, label=name) for key, name in users.items()]
                    ),
                }
            ),
            errors=errors,
            last_step=False,
        )

    async def _phone(self, partner_id: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        partner, taken = (
            self._partners[partner_id],
            self._other(partner_id).get(CONF_NOTIFY_SERVICE),
        )
        errors: dict[str, str] = {}
        if user_input is not None:
            phone = user_input.get(CONF_NOTIFY_SERVICE)
            if not phone:
                errors[CONF_NOTIFY_SERVICE] = "phone_missing"
            elif phone == taken:
                errors[CONF_NOTIFY_SERVICE] = "same_notify"
            else:
                partner[CONF_NOTIFY_SERVICE] = phone
                if all(CONF_NOTIFY_SERVICE in self._partners.get(p, {}) for p in PARTNER_IDS):
                    return await self.async_step_summary()
                return await self._person(PARTNER_B, None)
        key, field = _phone_field(
            CONF_NOTIFY_SERVICE,
            await _devices(self.hass),
            partner[CONF_USER_ID],
            current=partner.get(CONF_NOTIFY_SERVICE),
            taken=taken,
        )
        return self.async_show_form(
            step_id=f"{partner_id}_phone",
            data_schema=vol.Schema({key: field}),
            errors=errors,
            description_placeholders={"name": partner[CONF_NAME]},
            last_step=False,
        )

    async def async_step_summary(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show everything once more; both people can still be corrected (CFG-16)."""
        users = await self._users()
        labels = {device.target: device.label for device in await _devices(self.hass)}
        placeholders: dict[str, str] = {}
        for pid in PARTNER_IDS:
            partner = self._partners[pid]
            phone = partner[CONF_NOTIFY_SERVICE]
            placeholders |= {
                pid: partner[CONF_NAME],
                f"{pid}_user": users.get(partner[CONF_USER_ID], ""),
                f"{pid}_phone": labels.get(phone, phone),
            }
        return self.async_show_menu(
            step_id="summary",
            menu_options=["finish", PARTNER_A, PARTNER_B],
            description_placeholders=placeholders,
        )

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Create the entry."""
        return self.async_create_entry(
            title="Frisky",
            data={CONF_PARTNERS: self._partners},
            options=default_options(self.hass.config.language),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> FriskyOptionsFlow:
        """Return the options flow."""
        return FriskyOptionsFlow()


class FriskyOptionsFlow(OptionsFlow):
    """Everyday settings first, everything else under Advanced (CFG-5).

    Every page stores its changes and returns to the menu (CFG-8).
    """

    def __init__(self) -> None:
        """Initialize."""
        self._mood_id: str | None = None

    @property
    def _options(self) -> dict[str, Any]:
        return {
            **default_options(self.hass.config.language),
            **self.config_entry.options,
        }

    def _partner_opts(self, options: dict[str, Any]) -> dict[str, dict[str, Any]]:
        stored = options.get(OPT_PARTNER_SETTINGS, {})
        return {pid: {**default_partner_options(), **stored.get(pid, {})} for pid in PARTNER_IDS}

    def _partner(self, partner_id: str) -> dict[str, str]:
        partner: dict[str, str] = self.config_entry.data[CONF_PARTNERS][partner_id]
        return partner

    def _name(self, partner_id: str) -> str:
        return self._partner(partner_id)[CONF_NAME]

    def _store(self, changes: dict[str, Any]) -> None:
        """Store changes right away; the update listener reloads the entry (CFG-3)."""
        self.hass.config_entries.async_update_entry(
            self.config_entry, options={**self._options, **changes}
        )

    async def _save(self, changes: dict[str, Any]) -> ConfigFlowResult:
        """Store the changes of one page and return to the menu (CFG-8)."""
        self._store(changes)
        return await self.async_step_init()

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "moods",
                "quiet_hours",
                "notifications",
                "statistics",
                "partners",
                "advanced",
            ],
        )

    # --- partners ----------------------------------------------------------------------------

    async def async_step_partners(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change names and phones; the user stays, and so do the entity IDs (CFG-11, ENT-9)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            changed = {
                pid: {key: user_input.get(f"{pid}_{key}", "").strip() for key in PARTNER_FIELDS}
                for pid in PARTNER_IDS
            }
            first, second = changed[PARTNER_A], changed[PARTNER_B]
            if first[CONF_NOTIFY_SERVICE] == second[CONF_NOTIFY_SERVICE]:
                errors[f"{PARTNER_B}_{CONF_NOTIFY_SERVICE}"] = "same_notify"
            if _same_name(first[CONF_NAME], second[CONF_NAME]):
                errors[f"{PARTNER_B}_{CONF_NAME}"] = "same_name"
            for pid in PARTNER_IDS:
                if not changed[pid][CONF_NAME]:
                    errors[f"{pid}_{CONF_NAME}"] = "name_missing"
                if not changed[pid][CONF_NOTIFY_SERVICE]:
                    errors[f"{pid}_{CONF_NOTIFY_SERVICE}"] = "phone_missing"
            if not errors:
                partners = {pid: {**self._partner(pid), **changed[pid]} for pid in PARTNER_IDS}
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data={**self.config_entry.data, CONF_PARTNERS: partners}
                )
                return await self.async_step_init()
        devices = await _devices(self.hass)
        fields: dict[Any, Any] = {}
        for pid in PARTNER_IDS:
            partner = self._partner(pid)
            fields[vol.Required(f"{pid}_{CONF_NAME}", default=partner[CONF_NAME])] = TextSelector()
            key, field = _phone_field(
                f"{pid}_{CONF_NOTIFY_SERVICE}",
                devices,
                partner[CONF_USER_ID],
                current=partner[CONF_NOTIFY_SERVICE],
                taken=None,  # both may change at once
            )
            fields[key] = field
        return self.async_show_form(
            step_id="partners",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input),
            errors=errors,
            description_placeholders={
                "partner_a": self._name(PARTNER_A),
                "partner_b": self._name(PARTNER_B),
            },
        )

    # --- moods -------------------------------------------------------------------------------

    async def async_step_moods(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a mood, add one, or go back (MOOD-1, CFG-17)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            choice = user_input.get("mood")
            if choice == BACK_TO_MENU:
                return await self.async_step_init()
            if choice == ADD_MOOD:
                self._mood_id = None
                return await self.async_step_mood_edit()
            if choice:
                self._mood_id = choice
                return await self.async_step_mood()
            errors["mood"] = "mood_missing"
        moods = moods_from_options(self._options)
        choices = [SelectOptionDict(value=m.mood_id, label=m.label) for m in moods]
        # The labels come from the translations of the selector
        choices += [SelectOptionDict(value=v, label=v) for v in (ADD_MOOD, BACK_TO_MENU)]
        selector = SelectSelector(
            SelectSelectorConfig(
                options=choices, mode=SelectSelectorMode.LIST, translation_key="mood_choice"
            )
        )
        return self.async_show_form(
            step_id="moods",
            data_schema=vol.Schema({vol.Optional("mood"): selector}),
            errors=errors,
            last_step=False,
        )

    def _mood(self) -> Mood | None:
        """Return the mood that was picked."""
        moods = moods_from_options(self._options)
        return next((m for m in moods if m.mood_id == self._mood_id), None)

    async def async_step_mood(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Edit or delete the picked mood."""
        mood = self._mood()
        if mood is None:  # deleted in another window
            return await self.async_step_moods()
        return self.async_show_menu(
            step_id="mood",
            menu_options=["mood_edit", "mood_delete", "moods"],
            description_placeholders={"mood": mood.label},
        )

    async def async_step_mood_delete(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask before a mood is deleted (CFG-18)."""
        mood = self._mood()
        if mood is None:
            return await self.async_step_moods()
        errors: dict[str, str] = {}
        if user_input is not None:
            rest = (m for m in moods_from_options(self._options) if m.mood_id != mood.mood_id)
            try:
                return await self._save({OPT_MOODS: moods_to_options(normalize_moods(rest))})
            except RuleError as err:
                errors["base"] = str(err)
        return self.async_show_form(
            step_id="mood_delete",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={"mood": mood.label},
        )

    async def async_step_mood_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add or edit a mood; whether it is a no is fixed for built-in ones (CFG-9)."""
        moods = moods_from_options(self._options)
        current = self._mood()
        if current is None and self._mood_id is not None:  # deleted in another window
            return await self.async_step_moods()
        errors: dict[str, str] = {}
        if user_input is not None and not MOOD_IMAGE.fullmatch(user_input.get("image", "").strip()):
            errors["image"] = "invalid_image"
        elif user_input is not None:
            try:
                updated = _apply_mood_edit(moods, current, user_input)
            except RuleError as err:
                errors["base"] = str(err)
            else:
                return await self._save({OPT_MOODS: moods_to_options(updated)})
        defaults = user_input or {
            "name": current.name if current else "",
            "emoji": current.emoji if current else "",
            "image": current.image if current else "",
            "blocks_all": current.blocks_all if current else False,
        }
        fields: dict[Any, Any] = {
            vol.Required("name", default=defaults["name"]): TextSelector(),
            # No default: an emptied field is not sent and would get the old emoji back
            vol.Optional(
                "emoji", description={"suggested_value": defaults.get("emoji", "")}
            ): TextSelector(),
            vol.Optional(
                "image", description={"suggested_value": defaults.get("image", "")}
            ): TextSelector(),
        }
        if current is None or current.mood_id not in BUILT_IN_MOODS:
            fields[vol.Required("blocks_all", default=defaults["blocks_all"])] = BooleanSelector()
        if current is None or current.mood_id not in ("not_tonight", ONLY_WITH_ITSELF):
            fixed = {ONLY_WITH_ITSELF, current.mood_id if current else None}
            others = [m for m in moods if not m.blocks_all and m.mood_id not in fixed]
            chosen = {m.mood_id for m in others}  # everything, until the couple changes it
            if user_input is not None:
                chosen = set(user_input.get("matches_with", ()))
            elif current is not None and not current.blocks_all:
                chosen &= current.matches_with
            fields[
                vol.Optional("matches_with", description={"suggested_value": sorted(chosen)})
            ] = _select(
                [SelectOptionDict(value=m.mood_id, label=m.label) for m in others], multiple=True
            )
        return self.async_show_form(
            step_id="mood_edit", data_schema=vol.Schema(fields), errors=errors
        )

    # --- quiet hours -------------------------------------------------------------------------

    async def async_step_quiet_hours(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the partner whose quiet hours to edit."""
        return self.async_show_menu(
            step_id="quiet_hours",
            menu_options=[f"quiet_hours_{pid}" for pid in PARTNER_IDS],
            description_placeholders={
                "partner_a": self._name(PARTNER_A),
                "partner_b": self._name(PARTNER_B),
            },
        )

    async def async_step_quiet_hours_partner_a(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Quiet hours of partner A."""
        return await self._quiet_hours(PARTNER_A, user_input)

    async def async_step_quiet_hours_partner_b(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Quiet hours of partner B."""
        return await self._quiet_hours(PARTNER_B, user_input)

    async def _quiet_hours(
        self, partner_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Up to three windows per partner (LIFE-13)."""
        options = self._options
        partners = self._partner_opts(options)
        if user_input is not None:
            partners[partner_id][P_QUIET_HOURS] = [
                {
                    "start": user_input[f"window_{n}_start"],
                    "end": user_input[f"window_{n}_end"],
                    "weekdays": sorted(int(d) for d in user_input[f"window_{n}_weekdays"]),
                }
                for n in range(1, QUIET_WINDOWS + 1)
                if user_input[f"window_{n}_enabled"]
            ]
            return await self._save({OPT_PARTNER_SETTINGS: partners})
        existing = partners[partner_id][P_QUIET_HOURS]
        fields: dict[Any, Any] = {}
        for n in range(1, QUIET_WINDOWS + 1):
            window = existing[n - 1] if n <= len(existing) else None
            start = window["start"] if window else "22:00:00"
            end = window["end"] if window else "07:00:00"
            weekdays = [str(d) for d in window["weekdays"]] if window else _WEEKDAYS
            fields[vol.Required(f"window_{n}_enabled", default=window is not None)] = (
                BooleanSelector()
            )
            fields[vol.Required(f"window_{n}_start", default=start)] = TimeSelector()
            fields[vol.Required(f"window_{n}_end", default=end)] = TimeSelector()
            fields[vol.Required(f"window_{n}_weekdays", default=weekdays)] = SelectSelector(
                SelectSelectorConfig(
                    options=_WEEKDAYS,
                    multiple=True,
                    translation_key="weekday",
                    mode=SelectSelectorMode.LIST,
                )
            )
        return self.async_show_form(
            step_id=f"quiet_hours_{partner_id}",
            data_schema=vol.Schema(fields),
            description_placeholders={"partner": self._name(partner_id)},
        )

    # --- notifications -----------------------------------------------------------------------

    async def async_step_notifications(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Settings and texts are two pages (CFG-19)."""
        return self.async_show_menu(
            step_id="notifications",
            menu_options=["notification_settings", "notification_messages"],
        )

    async def async_step_notification_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Self confirmation and page to open (NOTIF-15, NOTIF-22)."""
        options = self._options
        partners = self._partner_opts(options)
        errors: dict[str, str] = {}
        if user_input is not None:
            path = user_input.get(OPT_DASHBOARD_PATH, "").strip()
            if not path or DASHBOARD_PATH.fullmatch(path):
                for pid in PARTNER_IDS:
                    partners[pid][P_SELF_CONFIRMATION] = user_input[f"{pid}_self_confirmation"]
                return await self._save({OPT_PARTNER_SETTINGS: partners, OPT_DASHBOARD_PATH: path})
            errors[OPT_DASHBOARD_PATH] = "invalid_path"
        fields: dict[Any, Any] = {
            vol.Required(
                f"{pid}_self_confirmation", default=partners[pid][P_SELF_CONFIRMATION]
            ): BooleanSelector()
            for pid in PARTNER_IDS
        }
        fields[
            vol.Optional(
                OPT_DASHBOARD_PATH,
                description={"suggested_value": options.get(OPT_DASHBOARD_PATH, "")},
            )
        ] = TextSelector()
        return self.async_show_form(
            step_id="notification_settings",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input),
            errors=errors,
            description_placeholders=self._placeholders(),
        )

    async def async_step_notification_messages(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Texts of the messages (NOTIF-10, NOTIF-24)."""
        options = self._options
        errors: dict[str, str] = {}
        if user_input is not None:
            standard = default_options(options[OPT_LANGUAGE])[OPT_MESSAGES]
            messages: dict[str, str] = {}
            for type_ in NotificationType:
                field = f"message_{type_.value}"
                text = user_input.get(field, "").strip() or standard[type_.value]
                if not is_valid(text, MESSAGE_PLACEHOLDERS.get(type_, ())):
                    errors[field] = "invalid_placeholder"
                messages[type_.value] = text
            if not errors:
                return await self._save({OPT_MESSAGES: messages})
        texts = {f"message_{t.value}": options[OPT_MESSAGES][t.value] for t in NotificationType}
        fields = {
            # Not required, so that an emptied field can bring the standard text back
            vol.Optional(key, description={"suggested_value": text}): TextSelector()
            for key, text in texts.items()
        }
        return self.async_show_form(
            step_id="notification_messages",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input),
            errors=errors,
            # The texts name the tokens a message may use; show them literally (I18N-14).
            description_placeholders={
                "time": "{time}",
                "count": "{count}",
                "matches": "{matches}",
            },
        )

    # --- statistics --------------------------------------------------------------------------

    async def async_step_statistics(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Retention and summary (STAT-8, STAT-14). Consent is per partner via switches."""
        options = self._options
        if user_input is not None:
            return await self._save(user_input)
        schema = vol.Schema(
            {
                vol.Required(OPT_RETENTION, default=options[OPT_RETENTION]): _number(30, 1825),
                vol.Required(OPT_SUMMARY, default=options[OPT_SUMMARY]): SelectSelector(
                    SelectSelectorConfig(
                        options=["off", "weekly", "monthly"], translation_key="summary"
                    )
                ),
                vol.Required(OPT_SUMMARY_TIME, default=options[OPT_SUMMARY_TIME]): TimeSelector(),
            }
        )
        return self.async_show_form(step_id="statistics", data_schema=schema)

    # --- advanced ----------------------------------------------------------------------------

    async def async_step_advanced(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Everything that works fine with its default (CFG-5)."""
        options = self._options
        partners = self._partner_opts(options)
        if user_input is not None:
            for pid in PARTNER_IDS:
                partners[pid][P_DEFAULT_DURATION] = int(
                    user_input.pop(f"{pid}_default_duration_minutes")
                )
            try:
                presets = _parse_presets(user_input.pop(OPT_DURATION_PRESETS))
            except ValueError:
                return self.async_show_form(
                    step_id="advanced",
                    data_schema=self._advanced_schema(options, partners),
                    errors={OPT_DURATION_PRESETS: "invalid_presets"},
                    description_placeholders=self._placeholders(),
                )
            user_input[OPT_DURATION_PRESETS] = presets
            reset = user_input.pop(OPT_DAILY_RESET, None)
            cleaned = {k: int(v) if isinstance(v, float) else v for k, v in user_input.items()}
            return await self._save(
                {
                    **cleaned,
                    OPT_DAILY_RESET: reset or None,
                    OPT_PARTNER_SETTINGS: partners,
                }
            )
        return self.async_show_form(
            step_id="advanced",
            data_schema=self._advanced_schema(options, partners),
            description_placeholders=self._placeholders(),
        )

    def _placeholders(self) -> dict[str, str]:
        return {"partner_a": self._name(PARTNER_A), "partner_b": self._name(PARTNER_B)}

    def _advanced_schema(
        self, options: dict[str, Any], partners: dict[str, dict[str, Any]]
    ) -> vol.Schema:
        fields: dict[Any, Any] = {
            vol.Required(OPT_DEBOUNCE, default=options[OPT_DEBOUNCE]): _number(0, 300),
            vol.Required(OPT_MATCH_HOLD, default=options[OPT_MATCH_HOLD]): _number(0, 720),
            vol.Required(OPT_CLEAR_AFTER_MATCH, default=options[OPT_CLEAR_AFTER_MATCH]): _number(
                0, 720
            ),
            vol.Required(OPT_EXPIRY_REMINDER, default=options[OPT_EXPIRY_REMINDER]): _number(
                0, 240
            ),
            vol.Optional(
                OPT_DAILY_RESET,
                description={"suggested_value": options[OPT_DAILY_RESET]},
            ): TimeSelector(),
            vol.Required(OPT_RECIPROCAL, default=options[OPT_RECIPROCAL]): BooleanSelector(),
            vol.Required(
                OPT_DURATION_PRESETS,
                default=", ".join(str(m) for m in options[OPT_DURATION_PRESETS]),
            ): TextSelector(),
        }
        for pid in PARTNER_IDS:
            fields[
                vol.Required(
                    f"{pid}_default_duration_minutes", default=partners[pid][P_DEFAULT_DURATION]
                )
            ] = _number(15, 1440, 15)
        return vol.Schema(fields)


def _parse_presets(value: str) -> list[int]:
    """Parse ``"30, 60, 120"`` into minutes, 15 to 1440 each (LIFE-2, LIFE-3)."""
    minutes = sorted({int(part) for part in value.replace(";", ",").split(",") if part.strip()})
    if not minutes or not all(15 <= m <= 1440 for m in minutes):
        raise ValueError("invalid_presets")
    return minutes


def _apply_mood_edit(
    moods: tuple[Mood, ...], current: Mood | None, data: dict[str, Any]
) -> tuple[Mood, ...]:
    """Add or edit a mood and return all moods (MOOD-1)."""
    if current is None:
        taken = {m.mood_id for m in moods}
        base = slugify(data["name"]) or "mood"
        mood_id, counter = base, 2
        while mood_id in taken:
            mood_id, counter = f"{base}_{counter}", counter + 1
        current = Mood(mood_id, data["name"], max((m.order for m in moods), default=-1) + 1)
        moods = (*moods, current)
    edited = replace(
        current,
        name=data["name"],
        emoji=data.get("emoji", ""),
        image=data.get("image", "").strip(),
        blocks_all=data.get("blocks_all", current.blocks_all),
    )
    chosen = frozenset(data.get("matches_with", ()))
    return normalize_moods(
        replace(edited, matches_with=chosen)
        if m.mood_id == edited.mood_id
        else replace(m, matches_with=m.matches_with - {edited.mood_id})  # MATCH-2
        for m in moods
    )
