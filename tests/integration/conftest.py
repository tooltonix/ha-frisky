"""Fixtures for Home Assistant integration tests."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.auth.models import User
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
from homeassistant.core import HomeAssistant, ServiceCall
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.frisky.const import (
    CONF_NAME,
    CONF_NOTIFY_SERVICE,
    CONF_PARTNERS,
    CONF_USER_ID,
    DOMAIN,
    PARTNER_A,
    PARTNER_B,
)
from custom_components.frisky.options import default_options


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable custom integrations in every test."""


@pytest.fixture(autouse=True)
def frontend(hass: HomeAssistant) -> Iterator[None]:
    """Stand in for the frontend: its files are not installed, and no port may be opened."""
    mock_component(hass, "frontend")
    hass.data[DATA_EXTRA_MODULE_URL] = UrlManager(lambda *_: None, [])
    with patch("homeassistant.components.http.HomeAssistantHTTP.start", AsyncMock()):
        yield


class NotifyRecorder:
    """Captures calls to the two partners' notify services."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def handler(self, call: ServiceCall) -> None:
        self.calls.append((call.service, dict(call.data)))

    def messages(self, service: str | None = None) -> list[str]:
        return [
            data["message"]
            for name, data in self.calls
            if (service is None or name == service) and data["message"] != "clear_notification"
        ]

    def clears(self, service: str) -> int:
        return sum(
            1
            for name, data in self.calls
            if name == service and data["message"] == "clear_notification"
        )

    def reset(self) -> None:
        self.calls.clear()


@pytest.fixture
async def users(hass: HomeAssistant) -> dict[str, User]:
    """Two partner users and an unrelated household user."""
    groups = [GROUP_ID_USER]  # ordinary, non-admin household users
    return {
        "a": await hass.auth.async_create_user("Alex", group_ids=groups),
        "b": await hass.auth.async_create_user("Sam", group_ids=groups),
        "guest": await hass.auth.async_create_user("Guest", group_ids=groups),
    }


@pytest.fixture
def notify(hass: HomeAssistant) -> NotifyRecorder:
    """Register fake mobile app notify services."""
    recorder = NotifyRecorder()
    hass.services.async_register("notify", "mobile_app_alex", recorder.handler)
    hass.services.async_register("notify", "mobile_app_sam", recorder.handler)
    return recorder


@pytest.fixture
def entry_data(users: dict[str, User]) -> dict[str, Any]:
    """Config entry data for two partners."""
    return {
        CONF_PARTNERS: {
            PARTNER_A: {
                CONF_NAME: "Alex",
                CONF_USER_ID: users["a"].id,
                CONF_NOTIFY_SERVICE: "notify.mobile_app_alex",
            },
            PARTNER_B: {
                CONF_NAME: "Sam",
                CONF_USER_ID: users["b"].id,
                CONF_NOTIFY_SERVICE: "notify.mobile_app_sam",
            },
        }
    }


@pytest.fixture
async def entry(
    hass: HomeAssistant, entry_data: dict[str, Any], notify: NotifyRecorder
) -> MockConfigEntry:
    """A set-up Frisky entry."""
    config_entry = MockConfigEntry(
        domain=DOMAIN, title="Frisky", data=entry_data, options=default_options("en")
    )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
