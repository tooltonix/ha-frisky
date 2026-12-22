"""Tests for the config and options flow (CFG-*)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from homeassistant import config_entries
from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import slugify
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.frisky.const import CONF_PARTNERS, DOMAIN
from custom_components.frisky.schema import vol

from .conftest import NotifyRecorder


async def test_full_setup(
    hass: HomeAssistant, users: dict[str, User], notify: NotifyRecorder
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "partner_a"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Alex", "user_id": users["a"].id, "notify_service": "notify.mobile_app_alex"},
    )
    assert result["step_id"] == "partner_b"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Sam", "user_id": users["a"].id, "notify_service": "notify.mobile_app_sam"},
    )
    assert result["errors"] == {"user_id": "same_user"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Sam", "user_id": users["b"].id, "notify_service": "notify.mobile_app_alex"},
    )
    assert result["errors"] == {"notify_service": "same_notify"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Sam", "user_id": users["b"].id, "notify_service": "notify.mobile_app_sam"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Frisky"
    assert set(result["data"][CONF_PARTNERS]) == {"partner_a", "partner_b"}
    assert [m["mood_id"] for m in result["options"]["moods"]] == [
        "not_tonight",
        "yes_please",
        "surprise_me",
        "just_cuddle",
    ]
    await hass.async_block_till_done()


async def test_second_couple_is_aborted(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # CFG-1: one couple per Home Assistant, no "Add service" button
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def _open(hass: HomeAssistant, entry: MockConfigEntry, *steps: str) -> dict[str, Any]:
    """Open the options and walk through menu entries."""
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    return await _go(hass, flow, *steps)


async def _go(hass: HomeAssistant, flow: Any, *steps: str) -> dict[str, Any]:
    for step in steps:
        assert flow["type"] is FlowResultType.MENU
        assert step in flow["menu_options"]
        flow = await _submit(hass, flow, {"next_step_id": step})
    return cast(dict[str, Any], flow)


async def _submit(hass: HomeAssistant, flow: Any, data: dict[str, Any]) -> dict[str, Any]:
    result = await hass.config_entries.options.async_configure(flow["flow_id"], data)
    return cast(dict[str, Any], result)


async def _saved(hass: HomeAssistant, flow: dict[str, Any]) -> None:
    """CFG-8: every page stores its changes and ends in the menu."""
    assert flow["step_id"] == "init"
    await hass.async_block_till_done()


def _suggested(flow: Any, key: str) -> list[str]:
    field = next(k for k in flow["data_schema"].schema if k == key)
    return field.description["suggested_value"]


def _values(flow: dict[str, Any], field: str) -> list[str]:
    return [o["value"] for o in flow["data_schema"].schema[field].config["options"]]


def _moods(entry: MockConfigEntry) -> dict[str, dict[str, Any]]:
    return {m["mood_id"]: m for m in entry.options["moods"]}


CUDDLE = {"name": "Cuddle", "emoji": "🤗", "blocks_all": False}
ADVANCED = {
    "debounce_seconds": 30,
    "match_hold_minutes": 60,
    "clear_after_match_minutes": 0,
    "expiry_reminder_minutes": 15,
    "reciprocal_sharing": False,
    "partner_a_default_duration_minutes": 120,
    "partner_b_default_duration_minutes": 360,
    "duration_presets": "30, 60, 180",
}
QUIET = {
    "window_1_enabled": True,
    "window_1_start": "08:00:00",
    "window_1_end": "17:00:00",
    "window_1_weekdays": ["0", "1", "2", "3", "4"],
    "window_2_enabled": True,
    "window_2_start": "23:00:00",
    "window_2_end": "07:00:00",
    "window_2_weekdays": ["0", "1", "2", "3", "4", "5", "6"],
    "window_3_enabled": False,
    "window_3_start": "12:00:00",
    "window_3_end": "13:00:00",
    "window_3_weekdays": [],
}


async def test_sc_72_phones_by_name(
    hass: HomeAssistant, users: dict[str, User], notify: NotifyRecorder
) -> None:
    # CFG-10
    async def register(device: str, user_id: str, renamed: str | None = None) -> None:
        slug = slugify(f"mobile_app_{device}")
        hass.services.async_register("notify", slug, notify.handler)
        app = MockConfigEntry(domain="mobile_app", data={"device_name": device, "user_id": user_id})
        app.add_to_hass(hass)
        registry = dr.async_get(hass)
        created = registry.async_get_or_create(
            config_entry_id=app.entry_id, identifiers={("mobile_app", device)}, name=device
        )
        registry.async_update_device(created.id, name_by_user=renamed)

    await register("X100", users["b"].id, "Blue phone")
    await register("Tablet", users["a"].id)
    await register("tablet two", users["a"].id, "Tablet")
    await register("Old", "gone")
    MockConfigEntry(domain="mobile_app", data={}).add_to_hass(hass)
    MockConfigEntry(
        domain="mobile_app", data={"device_name": "No push", "user_id": users["a"].id}
    ).add_to_hass(hass)
    for service in ("persistent_notification", "send_message", "family"):
        hass.services.async_register("notify", service, notify.handler)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["data_schema"] is not None
    options = result["data_schema"].schema["notify_service"].config["options"]
    assert [(o["value"], o["label"]) for o in options] == [
        ("notify.mobile_app_x100", "Blue phone (Sam)"),
        ("notify.mobile_app_old", "Old"),
        ("notify.mobile_app_tablet", "Tablet (Alex) - mobile_app_tablet"),
        ("notify.mobile_app_tablet_two", "Tablet (Alex) - mobile_app_tablet_two"),
        ("notify.family", "notify.family"),
        ("notify.mobile_app_alex", "notify.mobile_app_alex"),
        ("notify.mobile_app_sam", "notify.mobile_app_sam"),
    ]


async def test_options_timing_and_privacy(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    flow = await _open(hass, entry)
    assert flow["menu_options"] == [
        "moods",
        "quiet_hours",
        "notifications",
        "statistics",
        "partners",
        "advanced",
    ]
    flow = await _go(hass, flow, "advanced")
    flow = await _submit(hass, flow, {**ADVANCED, "duration_presets": "5"})
    assert flow["errors"] == {"duration_presets": "invalid_presets"}
    await _saved(hass, await _submit(hass, flow, ADVANCED))
    assert entry.options["debounce_seconds"] == 30
    assert entry.options["duration_presets"] == [30, 60, 180]
    assert entry.options["partner_settings"]["partner_b"]["default_duration_minutes"] == 360


async def test_sc_70_every_page_is_saved_on_its_own(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    # CFG-8, CFG-3
    first = entry.runtime_data
    flow = await _open(hass, entry, "quiet_hours", "quiet_hours_partner_a")
    flow = await _submit(hass, flow, QUIET)
    await _saved(hass, flow)
    assert len(entry.options["partner_settings"]["partner_a"]["quiet_hours"]) == 2
    assert entry.runtime_data is not first  # already in use

    # the dialog goes on, and the next page keeps what the first one stored
    flow = await _go(hass, flow, "advanced")
    await _saved(hass, await _submit(hass, flow, ADVANCED))
    settings = entry.options["partner_settings"]["partner_a"]
    assert len(settings["quiet_hours"]) == 2
    assert settings["default_duration_minutes"] == 120

    # closing the dialog keeps everything that was saved; an open page changes nothing
    stored = dict(entry.options)
    flow = await _open(hass, entry, "quiet_hours", "quiet_hours_partner_a")
    hass.config_entries.options.async_abort(flow["flow_id"])
    assert dict(entry.options) == stored


async def test_every_saving_page_has_a_save_button() -> None:
    # CFG-8: "Save" instead of the general "Submit"
    path = Path(__file__).parents[2] / "custom_components" / DOMAIN / "strings.json"
    steps = json.loads(path.read_text(encoding="utf-8"))["options"]["step"]
    without = {step for step, texts in steps.items() if "submit" not in texts}
    assert without == {"init", "moods", "quiet_hours"}


async def test_options_add_edit_delete_mood(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # MOOD-1, MATCH-1, MATCH-2: everything that is a yes is selected at first
    flow = await _submit(hass, await _open(hass, entry, "moods"), {"mood": "__add__"})
    assert _values(flow, "matches_with") == ["yes_please", "surprise_me"]
    assert _suggested(flow, "matches_with") == ["surprise_me", "yes_please"]
    await _saved(hass, await _submit(hass, flow, {**CUDDLE, "matches_with": ["yes_please"]}))
    moods = _moods(entry)
    assert moods["cuddle"]["matches_with"] == ["cuddle", "yes_please"]
    assert "cuddle" in moods["yes_please"]["matches_with"]
    assert "cuddle" not in moods["surprise_me"]["matches_with"]

    # The other side shows the same; an emptied field is not sent
    flow = await _submit(hass, await _open(hass, entry, "moods"), {"mood": "yes_please"})
    assert _values(flow, "matches_with") == ["surprise_me", "cuddle"]
    assert _suggested(flow, "matches_with") == ["cuddle", "surprise_me"]
    await _saved(
        hass, await _submit(hass, flow, {"name": "Gladly", "matches_with": ["surprise_me"]})
    )
    moods = _moods(entry)
    assert (moods["yes_please"]["name"], moods["yes_please"]["emoji"]) == ("Gladly", "")
    assert moods["yes_please"]["matches_with"] == ["surprise_me", "yes_please"]
    assert moods["cuddle"]["matches_with"] == ["cuddle"]

    flow = await _submit(hass, await _open(hass, entry, "moods"), {"mood": "not_tonight"})
    await _saved(hass, await _submit(hass, flow, {"name": "Nope", "delete": True}))
    assert "not_tonight" not in _moods(entry)


async def test_sc_71_always_a_no(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # CFG-9, MOOD-5
    flow = await _submit(hass, await _open(hass, entry, "moods"), {"mood": "__add__"})
    flow = await _submit(hass, flow, {**CUDDLE, "matches_with": ["yes_please"]})
    flow = await _submit(hass, await _go(hass, flow, "moods"), {"mood": "cuddle"})
    flow = await _submit(hass, flow, {**CUDDLE, "blocks_all": True, "matches_with": ["yes_please"]})
    moods = _moods(entry)
    assert moods["cuddle"]["blocks_all"] is True
    assert moods["cuddle"]["matches_with"] == []
    assert "cuddle" not in moods["yes_please"]["matches_with"]

    # No longer a no: everything is selected again
    flow = await _submit(hass, await _go(hass, flow, "moods"), {"mood": "cuddle"})
    assert _suggested(flow, "matches_with") == ["surprise_me", "yes_please"]


async def test_mood_count_is_checked(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # MOOD-2, CFG-4
    flow = await _open(hass, entry)
    for mood in ("surprise_me", "just_cuddle"):
        flow = await _submit(hass, await _go(hass, flow, "moods"), {"mood": mood})
        flow = await _submit(hass, flow, {"name": "x", "delete": True})
    flow = await _submit(hass, await _go(hass, flow, "moods"), {"mood": "yes_please"})
    flow = await _submit(hass, flow, {"name": "x", "delete": True})
    assert flow["errors"] == {"base": "mood_count"}


async def test_options_quiet_hours_and_statistics(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    # LIFE-13: several windows per partner
    flow = await _open(hass, entry, "quiet_hours")
    assert flow["menu_options"] == ["quiet_hours_partner_a", "quiet_hours_partner_b"]
    flow = await _submit(hass, await _go(hass, flow, "quiet_hours_partner_b"), QUIET)
    flow = await _go(hass, flow, "statistics")
    flow = await _submit(
        hass,
        flow,
        {
            "statistics_retention_days": 90,
            "statistics_summary": "monthly",
            "summary_time": "09:30:00",
        },
    )
    flow = await _go(hass, flow, "notifications")
    flow = await _submit(hass, flow, flow["data_schema"]({}))
    await _saved(hass, flow)
    assert entry.options["partner_settings"]["partner_b"]["quiet_hours"] == [
        {"start": "08:00:00", "end": "17:00:00", "weekdays": [0, 1, 2, 3, 4]},
        {"start": "23:00:00", "end": "07:00:00", "weekdays": [0, 1, 2, 3, 4, 5, 6]},
    ]
    assert entry.options["partner_settings"]["partner_a"]["quiet_hours"] == []
    assert entry.options["statistics_summary"] == "monthly"


async def test_sc_86_page_to_open_must_be_a_local_path(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    # NOTIF-22, CFG-4: an address of another server is refused, the other inputs stay.
    flow = await _open(hass, entry, "notifications")
    data = {**flow["data_schema"]({}), "message_match": "Hello"}
    for wrong in ("https://example.com/mood", "//example.com", "mood", "/two words"):
        flow = await _submit(hass, flow, {**data, "dashboard_path": wrong})
        assert flow["errors"] == {"dashboard_path": "invalid_path"}
    suggested = {
        str(key): (key.description or {}).get("suggested_value")
        for key in flow["data_schema"].schema
    }
    assert suggested["message_match"] == "Hello"
    await _saved(
        hass, await _submit(hass, flow, {**data, "dashboard_path": " /dashboard-us/mood "})
    )
    assert entry.options["dashboard_path"] == "/dashboard-us/mood"

    flow = await _open(hass, entry, "notifications")
    await _saved(hass, await _submit(hass, flow, flow["data_schema"]({})))
    assert entry.options["dashboard_path"] == ""  # cleared


async def test_sc_87_new_name_and_phone(
    hass: HomeAssistant, entry: MockConfigEntry, users: dict[str, User], notify: NotifyRecorder
) -> None:
    # CFG-11, ENT-9
    hass.services.async_register("notify", "mobile_app_new", notify.handler)
    ids = {
        e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    flow = await _open(hass, entry, "partners")
    data = flow["data_schema"]({})
    assert data == {
        "partner_a_name": "Alex",
        "partner_a_notify_service": "notify.mobile_app_alex",
        "partner_b_name": "Sam",
        "partner_b_notify_service": "notify.mobile_app_sam",
    }
    same = {**data, "partner_b_notify_service": "notify.mobile_app_alex", "partner_a_name": " "}
    flow = await _submit(hass, flow, same)
    assert flow["errors"] == {
        "partner_b_notify_service": "same_notify",
        "partner_a_name": "name_missing",
    }
    new = {**data, "partner_a_name": "Alexis", "partner_a_notify_service": "notify.mobile_app_new"}
    flow = await _submit(hass, flow, new)
    await _saved(hass, flow)
    flow = await _go(hass, flow, "notifications")
    assert flow["description_placeholders"]["partner_a"] == "Alexis"
    data = {**flow["data_schema"]({}), "partner_a_self_confirmation": True}
    await _saved(hass, await _submit(hass, flow, data))

    assert entry.data[CONF_PARTNERS]["partner_a"] == {
        "name": "Alexis",
        "user_id": users["a"].id,
        "notify_service": "notify.mobile_app_new",
    }
    assert {
        e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    } == ids
    await entry.runtime_data.async_set_mood("partner_a", "surprise_me")
    assert [service for service, _ in notify.calls] == ["mobile_app_new"]


async def test_sc_87_a_phone_that_is_gone_must_be_replaced(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    hass.services.async_remove("notify", "mobile_app_sam")
    flow = await _open(hass, entry, "partners")
    phone = next(k for k in flow["data_schema"].schema if k == "partner_b_notify_service")
    assert phone.default is vol.UNDEFINED


@pytest.mark.parametrize(
    ("mood", "fields"),
    [
        ("not_tonight", {"name", "emoji", "delete"}),
        ("yes_please", {"name", "emoji", "matches_with", "delete"}),
        ("just_cuddle", {"name", "emoji", "delete"}),
    ],
)
async def test_whether_a_built_in_mood_is_a_no_is_fixed(
    hass: HomeAssistant, entry: MockConfigEntry, mood: str, fields: set[str]
) -> None:
    # MATCH-17, CFG-9
    flow = await _submit(hass, await _open(hass, entry, "moods"), {"mood": mood})
    assert {str(key) for key in flow["data_schema"].schema} == fields
    before = _moods(entry)[mood]
    matches = {"matches_with": ["surprise_me"]} if mood == "yes_please" else {}
    await _saved(hass, await _submit(hass, flow, {"name": "Other", "emoji": "🤔", **matches}))
    assert _moods(entry)[mood] == {**before, "name": "Other", "emoji": "🤔"}
