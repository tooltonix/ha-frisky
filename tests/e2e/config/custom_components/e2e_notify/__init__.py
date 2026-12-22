"""Test helper: fake mobile-app notify services that record every call to a file."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.typing import ConfigType

DOMAIN = "e2e_notify"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register notify.mobile_app_alex and notify.mobile_app_sam."""
    log = Path(hass.config.path("e2e_notifications.jsonl"))

    def _write(line: str) -> None:
        with log.open("a", encoding="utf-8") as file:
            file.write(line + "\n")

    async def _record(call: ServiceCall) -> None:
        line = json.dumps({"service": call.service, **call.data}, ensure_ascii=False)
        await hass.async_add_executor_job(_write, line)

    for name in ("mobile_app_alex", "mobile_app_sam"):
        hass.services.async_register("notify", name, _record)
    return True
