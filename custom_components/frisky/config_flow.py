"""Config and options flow (08-configuration-flow)."""

from __future__ import annotations

from dataclasses import replace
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
    OPT_MATCH_HOLD,
    OPT_MESSAGES,
    OPT_MOODS,
    OPT_NUDGE_NOTIFICATIONS,
    OPT_PARTNER_SETTINGS,
    OPT_RECIPROCAL,
    OPT_RECORD_NUDGE,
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
from .core.models import Mood, NotificationType
from .core.rules import BUILT_IN_MOODS, RuleError, normalize_moods
from .options import default_options, default_partner_options, moods_from_options, moods_to_options
from .schema import vol

ADD_MOOD = "__add__"
MOBILE_APP = "mobile_app"
# Visible to the whole household, or useless without a target entity (CFG-10)
UNSUITABLE_NOTIFY = {"persistent_notification", "send_message"}
QUIET_WINDOWS = 3
PARTNER_FIELDS = (CONF_NAME, CONF_NOTIFY_SERVICE)
DASHBOARD_PATH = re.compile(r"/(?!/)\S*")  # a page of this Home Assistant only (NOTIF-22)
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


async def _phone_labels(hass: HomeAssistant) -> dict[str, str]:
    """Map mobile app notify services to "device name (user)" (CFG-10)."""
    registry = dr.async_get(hass)
    labels: dict[str, str] = {}
    for entry in hass.config_entries.async_entries(MOBILE_APP):
        name = entry.data.get("device_name")
        if not name:
            continue
        devices = dr.async_entries_for_config_entry(registry, entry.entry_id)
        label = next((d.name_by_user for d in devices if d.name_by_user), name)
        user = await hass.auth.async_get_user(entry.data.get("user_id", ""))
        if user is not None and user.name:
            label = f"{label} ({user.name})"
        # The same name the notify platform of mobile_app gives its service
        labels[slugify(f"{MOBILE_APP}_{name}")] = label
    return labels


async def _notify_choices(hass: HomeAssistant) -> list[SelectOptionDict]:
    """Phones by name first, then all other suitable notify services (CFG-10)."""
    services = set(hass.services.async_services_for_domain("notify")) - UNSUITABLE_NOTIFY
    labels = {k: v for k, v in (await _phone_labels(hass)).items() if k in services}
    shown = list(labels.values())
    phones = [
        SelectOptionDict(
            value=f"notify.{service}",
            label=label if shown.count(label) == 1 else f"{label} - {service}",
        )
        for service, label in sorted(labels.items(), key=lambda item: item[1].casefold())
    ]
    others = [
        SelectOptionDict(value=f"notify.{service}", label=f"notify.{service}")
        for service in sorted(services - set(labels))
    ]
    return phones + others


async def _partner_schema(hass: HomeAssistant, defaults: dict[str, Any]) -> vol.Schema:
    users = [
        SelectOptionDict(value=user.id, label=user.name or user.id)
        for user in await hass.auth.async_get_users()
        if user.is_active and not user.system_generated
    ]
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, "")): TextSelector(),
            vol.Required(CONF_USER_ID, default=defaults.get(CONF_USER_ID, vol.UNDEFINED)): _select(
                users
            ),
            vol.Required(
                CONF_NOTIFY_SERVICE, default=defaults.get(CONF_NOTIFY_SERVICE, vol.UNDEFINED)
            ): _select(await _notify_choices(hass)),
        }
    )


class FriskyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a couple."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self._partners: dict[str, dict[str, str]] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start with partner A."""
        return await self.async_step_partner_a()

    def _validate(self, partner_id: str, data: dict[str, str]) -> dict[str, str]:
        if partner_id == PARTNER_B:
            first = self._partners[PARTNER_A]
            if data[CONF_USER_ID] == first[CONF_USER_ID]:
                return {CONF_USER_ID: "same_user"}
            if data[CONF_NOTIFY_SERVICE] == first[CONF_NOTIFY_SERVICE]:
                return {CONF_NOTIFY_SERVICE: "same_notify"}
        return {}

    async def _partner_step(
        self, partner_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult | None:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = self._validate(partner_id, user_input)
            if not errors:
                self._partners[partner_id] = dict(user_input)
                return None
        return self.async_show_form(
            step_id=partner_id,
            data_schema=await _partner_schema(self.hass, user_input or {}),
            errors=errors,
        )

    async def async_step_partner_a(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for partner A."""
        return await self._partner_step(PARTNER_A, user_input) or await self.async_step_partner_b()

    async def async_step_partner_b(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for partner B, then create the entry."""
        result = await self._partner_step(PARTNER_B, user_input)
        if result is not None:
            return result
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
                pid: {key: user_input[f"{pid}_{key}"].strip() for key in PARTNER_FIELDS}
                for pid in PARTNER_IDS
            }
            phones = [changed[pid][CONF_NOTIFY_SERVICE] for pid in PARTNER_IDS]
            if phones[0] == phones[1]:
                errors[f"{PARTNER_B}_{CONF_NOTIFY_SERVICE}"] = "same_notify"
            for pid in PARTNER_IDS:
                if not changed[pid][CONF_NAME]:
                    errors[f"{pid}_{CONF_NAME}"] = "name_missing"
            if not errors:
                partners = {pid: {**self._partner(pid), **changed[pid]} for pid in PARTNER_IDS}
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data={**self.config_entry.data, CONF_PARTNERS: partners}
                )
                return await self.async_step_init()
        choices = await _notify_choices(self.hass)
        available = {choice["value"] for choice in choices}
        fields: dict[Any, Any] = {}
        for pid in PARTNER_IDS:
            partner = self._partner(pid)
            phone = partner[CONF_NOTIFY_SERVICE]
            fields[vol.Required(f"{pid}_{CONF_NAME}", default=partner[CONF_NAME])] = TextSelector()
            fields[
                vol.Required(
                    f"{pid}_{CONF_NOTIFY_SERVICE}",
                    # A phone that is gone cannot stay selected
                    default=phone if phone in available else vol.UNDEFINED,
                )
            ] = _select(choices)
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
        """Pick a mood to edit, or add one (MOOD-1)."""
        if user_input is not None:
            choice = user_input.get("mood")
            if choice is None:
                return await self.async_step_init()
            self._mood_id = None if choice == ADD_MOOD else choice
            return await self.async_step_mood_edit()
        moods = moods_from_options(self._options)
        choices = [SelectOptionDict(value=m.mood_id, label=m.label) for m in moods]
        choices.append(SelectOptionDict(value=ADD_MOOD, label="+"))
        return self.async_show_form(
            step_id="moods",
            data_schema=vol.Schema({vol.Optional("mood"): _select(choices)}),
            last_step=False,
        )

    async def async_step_mood_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add, edit or delete a mood; its rules follow in a second step (CFG-9)."""
        moods = moods_from_options(self._options)
        current = next((m for m in moods if m.mood_id == self._mood_id), None)
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                self._mood_id, updated = _apply_mood_edit(moods, current, user_input)
            except RuleError as err:
                errors["base"] = str(err)
            else:
                self._store({OPT_MOODS: moods_to_options(updated)})
                return await self.async_step_mood_rules()
        defaults = user_input or {
            "name": current.name if current else "",
            "emoji": current.emoji if current else "",
            "blocks_all": current.blocks_all if current else False,
        }
        fields: dict[Any, Any] = {
            vol.Required("name", default=defaults["name"]): TextSelector(),
            # No default: an emptied field is not sent and would get the old emoji back
            vol.Optional(
                "emoji", description={"suggested_value": defaults.get("emoji", "")}
            ): TextSelector(),
            vol.Required("blocks_all", default=defaults["blocks_all"]): BooleanSelector(),
        }
        if current is not None:
            fields[vol.Optional("delete", default=False)] = BooleanSelector()
        return self.async_show_form(
            step_id="mood_edit", data_schema=vol.Schema(fields), errors=errors
        )

    async def async_step_mood_rules(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask what a mood fits with, if there is anything to choose (CFG-9)."""
        moods = moods_from_options(self._options)
        current = next((m for m in moods if m.mood_id == self._mood_id), None)
        choices = _rule_choices(moods, current)
        if current is None or not choices:
            return await self.async_step_init()
        if user_input is not None:
            updated = _apply_rules(moods, current, user_input)
            return await self._save({OPT_MOODS: moods_to_options(updated)})
        selectable = {m.mood_id for m in choices}
        options = [SelectOptionDict(value=m.mood_id, label=m.label) for m in choices]
        fields: dict[Any, Any] = {
            vol.Optional(
                key, description={"suggested_value": sorted(getattr(current, key) & selectable)}
            ): _select(options, multiple=True)
            for key in ("matches_with", "nudge_with")
        }
        return self.async_show_form(
            step_id="mood_rules",
            data_schema=vol.Schema(fields),
            description_placeholders={"mood": current.label},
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
        """Nudges, self confirmation, page to open and texts (NOTIF-10, NOTIF-15, NOTIF-22)."""
        options = self._options
        partners = self._partner_opts(options)
        errors: dict[str, str] = {}
        if user_input is not None:
            path = user_input.get(OPT_DASHBOARD_PATH, "").strip()
            if path and not DASHBOARD_PATH.fullmatch(path):
                errors[OPT_DASHBOARD_PATH] = "invalid_path"
        if user_input is not None and not errors:
            for pid in PARTNER_IDS:
                partners[pid][P_SELF_CONFIRMATION] = user_input[f"{pid}_self_confirmation"]
            messages = {t.value: user_input[f"message_{t.value}"] for t in NotificationType}
            return await self._save(
                {
                    OPT_NUDGE_NOTIFICATIONS: user_input[OPT_NUDGE_NOTIFICATIONS],
                    OPT_PARTNER_SETTINGS: partners,
                    OPT_MESSAGES: messages,
                    OPT_DASHBOARD_PATH: path,
                }
            )
        fields: dict[Any, Any] = {
            vol.Required(
                OPT_NUDGE_NOTIFICATIONS, default=options[OPT_NUDGE_NOTIFICATIONS]
            ): BooleanSelector()
        }
        for pid in PARTNER_IDS:
            fields[
                vol.Required(f"{pid}_self_confirmation", default=partners[pid][P_SELF_CONFIRMATION])
            ] = BooleanSelector()
        fields[
            vol.Optional(
                OPT_DASHBOARD_PATH,
                description={"suggested_value": options.get(OPT_DASHBOARD_PATH, "")},
            )
        ] = TextSelector()
        for type_ in NotificationType:
            fields[
                vol.Required(f"message_{type_.value}", default=options[OPT_MESSAGES][type_.value])
            ] = TextSelector()
        return self.async_show_form(
            step_id="notifications",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input),
            errors=errors,
            description_placeholders={
                "partner_a": self._name(PARTNER_A),
                "partner_b": self._name(PARTNER_B),
                # The labels name the tokens a text may use; show them literally (I18N-14).
                "time": "{time}",
                "count": "{count}",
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
                vol.Required(OPT_RECORD_NUDGE, default=options[OPT_RECORD_NUDGE]): (
                    BooleanSelector()
                ),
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


def _rule_choices(moods: tuple[Mood, ...], current: Mood | None) -> list[Mood]:
    """Return the moods a rule can be set for: none that block, no fixed pairs (CFG-9)."""
    if current is None or current.blocks_all:
        return []
    built_in = current.mood_id in BUILT_IN_MOODS
    return [m for m in moods if not m.blocks_all and not (built_in and m.mood_id in BUILT_IN_MOODS)]


def _apply_mood_edit(
    moods: tuple[Mood, ...], current: Mood | None, data: dict[str, Any]
) -> tuple[str | None, tuple[Mood, ...]]:
    """Add, edit or delete a mood; return its ID (None if deleted) and all moods (MOOD-1)."""
    if current is not None and data.get("delete"):
        return None, normalize_moods(m for m in moods if m.mood_id != current.mood_id)
    if current is None:
        taken = {m.mood_id for m in moods}
        base = slugify(data["name"]) or "mood"
        mood_id, counter = base, 2
        while mood_id in taken:
            mood_id, counter = f"{base}_{counter}", counter + 1
        current = Mood(mood_id, data["name"], max((m.order for m in moods), default=-1) + 1)
        moods = (*moods, current)
    edited = replace(
        current, name=data["name"], emoji=data.get("emoji", ""), blocks_all=data["blocks_all"]
    )
    moods = tuple(edited if m.mood_id == edited.mood_id else m for m in moods)
    if edited.blocks_all:
        return edited.mood_id, _apply_rules(moods, edited, {})  # MOOD-5
    return edited.mood_id, normalize_moods(moods)


def _apply_rules(moods: tuple[Mood, ...], current: Mood, data: dict[str, Any]) -> tuple[Mood, ...]:
    """Set the rules of one mood and mirror them in all others (MATCH-2)."""
    target = current.mood_id
    chosen = {key: frozenset(data.get(key, ())) for key in ("matches_with", "nudge_with")}

    def mirrored(mood: Mood, key: str) -> frozenset[str]:
        if mood.mood_id == target:
            return chosen[key]
        rules: frozenset[str] = getattr(mood, key) - {target}
        return rules | {target} if mood.mood_id in chosen[key] else rules

    return normalize_moods(
        replace(
            m,
            matches_with=mirrored(m, "matches_with"),
            nudge_with=mirrored(m, "nudge_with"),
        )
        for m in moods
    )
