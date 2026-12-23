"""End-to-end test against a real, freshly started Home Assistant instance.

Usage::

    python tests/e2e/run_e2e.py --url http://localhost:8123 --config tests/e2e/.run/config

The instance must use ``tests/e2e/config`` (copied to the run directory) with this repository's
``custom_components/frisky`` mounted. All credentials are random test values created
at runtime for this throwaway instance and never written to disk.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import re
import secrets
import sqlite3
import sys
from typing import Any

import aiohttp

DOMAIN = "frisky"
MOOD_ALEX = "select.frisky_alex_mood"
MOOD_SAM = "select.frisky_sam_mood"
RESULT = "sensor.frisky_result"
ACCEPTED = "binary_sensor.frisky_match_accepted"


class E2EError(AssertionError):
    """A failed end-to-end expectation."""


def check(condition: bool, message: str) -> None:
    """Assert with a readable message."""
    if not condition:
        raise E2EError(message)
    print(f"  ✓ {message}")  # noqa: T201


class HomeAssistantClient:
    """Minimal REST/WebSocket client."""

    def __init__(self, session: aiohttp.ClientSession, url: str) -> None:
        self.session = session
        self.url = url.rstrip("/")
        self.client_id = f"{self.url}/"

    async def wait_until_up(self) -> None:
        for _ in range(180):
            try:
                async with self.session.get(f"{self.url}/api/") as resp:
                    if resp.status == 401:  # up, and asks for a token
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(1)
        raise E2EError("Home Assistant did not start")

    async def onboard(self) -> str:
        payload = {
            "client_id": self.client_id,
            "name": "Admin",
            "username": "admin",
            "password": secrets.token_urlsafe(24),
            "language": "en",
        }
        async with self.session.post(f"{self.url}/api/onboarding/users", json=payload) as resp:
            code = (await resp.json())["auth_code"]
        return await self._token(code)

    async def finish_onboarding(self, admin: str) -> None:
        """Complete the remaining steps; until then the start page redirects."""
        steps: dict[str, dict[str, Any]] = {
            "core_config": {},
            "analytics": {},
            "integration": {"client_id": self.client_id, "redirect_uri": self.client_id},
        }
        for step, payload in steps.items():
            status, _ = await self.request("POST", f"/api/onboarding/{step}", admin, payload)
            check(status == 200, f"onboarding step {step} finished")

    async def _token(self, code: str) -> str:
        data = {"grant_type": "authorization_code", "code": code, "client_id": self.client_id}
        async with self.session.post(f"{self.url}/auth/token", data=data) as resp:
            token: str = (await resp.json())["access_token"]
            return token

    async def ws(self, token: str, *messages: dict[str, Any]) -> list[Any]:
        results: list[Any] = []
        async with self.session.ws_connect(f"{self.url}/api/websocket") as socket:
            await socket.receive_json()
            await socket.send_json({"type": "auth", "access_token": token})
            await socket.receive_json()
            for number, message in enumerate(messages, start=1):
                await socket.send_json({"id": number, **message})
                reply = await socket.receive_json()
                if not reply.get("success"):
                    raise E2EError(f"WebSocket {message['type']} failed: {reply}")
                results.append(reply.get("result"))
        return results

    async def own_view(self, token: str) -> dict[str, Any] | None:
        """Return the caller's own view (SRV-4), or None if the command is rejected."""
        async with self.session.ws_connect(f"{self.url}/api/websocket") as socket:
            await socket.receive_json()
            await socket.send_json({"type": "auth", "access_token": token})
            await socket.receive_json()
            await socket.send_json({"id": 1, "type": f"{DOMAIN}/subscribe_own"})
            if not (await socket.receive_json())["success"]:
                return None
            view: dict[str, Any] = (await socket.receive_json())["event"]
            return view

    async def card_status(self) -> int:
        """Return the HTTP status of the card the start page loads, 0 if it loads none (CARD-1)."""
        async with self.session.get(f"{self.url}/") as resp:
            page = await resp.text()
        found = re.search(r"/frisky/frisky-card\.js\?v=\w+", page)
        if found is None:
            return 0
        async with self.session.get(f"{self.url}{found[0]}") as resp:
            return resp.status

    async def create_user(
        self, admin: str, name: str, group: str = "system-users"
    ) -> tuple[str, str]:
        """Create a user with random credentials and log in. Returns (id, token)."""
        username, password = name.lower(), secrets.token_urlsafe(24)
        (user,) = await self.ws(
            admin, {"type": "config/auth/create", "name": name, "group_ids": [group]}
        )
        await self.ws(
            admin,
            {
                "type": "config/auth_provider/homeassistant/create",
                "user_id": user["user"]["id"],
                "username": username,
                "password": password,
            },
        )
        flow_payload = {
            "client_id": self.client_id,
            "handler": ["homeassistant", None],
            "redirect_uri": self.client_id,
        }
        async with self.session.post(f"{self.url}/auth/login_flow", json=flow_payload) as resp:
            flow_id = (await resp.json())["flow_id"]
        login = {"username": username, "password": password, "client_id": self.client_id}
        async with self.session.post(f"{self.url}/auth/login_flow/{flow_id}", json=login) as resp:
            code = (await resp.json())["result"]
        return user["user"]["id"], await self._token(code)

    async def request(
        self, method: str, path: str, token: str, payload: dict[str, Any] | None = None
    ) -> tuple[int, Any]:
        headers = {"Authorization": f"Bearer {token}"}
        async with self.session.request(
            method, f"{self.url}{path}", json=payload, headers=headers
        ) as resp:
            body = await resp.text()
            return resp.status, json.loads(body) if body.startswith(("{", "[")) else body

    async def state(self, token: str, entity_id: str) -> str:
        status, body = await self.request("GET", f"/api/states/{entity_id}", token)
        if status != 200:
            raise E2EError(f"{entity_id} not found")
        return str(body["state"])

    async def service(
        self, token: str, domain: str, service: str, data: dict[str, Any], *, response: bool = False
    ) -> tuple[int, Any]:
        suffix = "?return_response" if response else ""
        return await self.request("POST", f"/api/services/{domain}/{service}{suffix}", token, data)


# Traces of a mood or an answer that must never reach the recorder database (PRIV-6, PRIV-7).
_TRACES = (
    "not_tonight",
    "yes_please",
    "surprise_me",
    "Not tonight",
    "Yes please",
    "Surprise me",
    "just_cuddle",
    "FRISKY|",
)


def database_leaks(config_dir: Path) -> list[str]:
    """Return every mood or answer trace found in the recorder database."""
    db = sqlite3.connect(f"file:{config_dir / 'home-assistant_v2.db'}?mode=ro", uri=True)
    try:
        rows = [r[0] for r in db.execute("SELECT shared_data FROM event_data")]
        rows += [r[0] for r in db.execute("SELECT shared_attrs FROM state_attributes")]
        rows += [r[0] for r in db.execute("SELECT state FROM states")]
    finally:
        db.close()
    return sorted({t for t in _TRACES for row in rows if row and t in row})


def read_notifications(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


async def run(url: str, config_dir: Path, restart_cmd: str | None) -> None:
    log = config_dir / "e2e_notifications.jsonl"
    async with aiohttp.ClientSession() as session:
        ha = HomeAssistantClient(session, url)
        print("Starting checks against", url)  # noqa: T201
        await ha.wait_until_up()
        admin = await ha.onboard()
        # An admin, because only admins may fire the event of a tapped notification over REST
        alex_id, alex = await ha.create_user(admin, "Alex", "system-admin")
        sam_id, sam = await ha.create_user(admin, "Sam")
        _, kid = await ha.create_user(admin, "Kid")  # SC-60: household member, no admin

        print("Config flow")  # noqa: T201
        _, flow = await ha.request(
            "POST", "/api/config/config_entries/flow", admin, {"handler": DOMAIN}
        )
        check(flow["step_id"] == "partner_a", "config flow starts with partner A")
        for data in (
            {"name": "Alex", "user_id": alex_id},
            {"notify_service": "notify.mobile_app_alex"},
            {"name": "Sam", "user_id": sam_id},
            {"notify_service": "notify.mobile_app_sam"},
            {"next_step_id": "finish"},
        ):
            _, flow = await ha.request(
                "POST", f"/api/config/config_entries/flow/{flow['flow_id']}", admin, data
            )
        check(flow["type"] == "create_entry", "config entry created")
        entry_id = flow["result"]["entry_id"]

        print("Options flow (advanced)")  # noqa: T201
        _, opt = await ha.request(
            "POST", "/api/config/config_entries/options/flow", admin, {"handler": entry_id}
        )
        _, opt = await ha.request(
            "POST",
            f"/api/config/config_entries/options/flow/{opt['flow_id']}",
            admin,
            {"next_step_id": "advanced"},
        )
        _, opt = await ha.request(
            "POST",
            f"/api/config/config_entries/options/flow/{opt['flow_id']}",
            admin,
            {
                "debounce_seconds": 2,
                "match_hold_minutes": 120,
                "clear_after_match_minutes": 0,
                "expiry_reminder_minutes": 30,
                "reciprocal_sharing": True,
                "partner_a_default_duration_minutes": 120,
                "partner_b_default_duration_minutes": 120,
            },
        )
        check(opt["step_id"] == "init", "options saved (debounce 2 s), back in the menu (CFG-8)")
        await asyncio.sleep(2)

        print("Dashboard card")  # noqa: T201
        await ha.finish_onboarding(admin)
        check(await ha.card_status() == 200, "the frontend loads the card by itself (CARD-1)")
        (texts,) = await ha.ws(
            alex,
            {
                "type": "frontend/get_translations",
                "language": "de",
                "category": "common",
                "integration": [DOMAIN],
            },
        )
        check(
            texts["resources"].get(f"component.{DOMAIN}.common.card_title") == "Meine Stimmung",
            "the card's texts reach the frontend (CARD-6)",
        )

        print("Entities and privacy")  # noqa: T201

        async def has_mood(token: str) -> bool:
            view = await ha.own_view(token)
            assert view is not None
            return view["mood"] is not None

        check(await ha.state(admin, MOOD_ALEX) == "unknown", "no mood looks like a hidden one")
        status, _ = await ha.service(
            alex, "select", "select_option", {"entity_id": MOOD_SAM, "option": "🔥 Yes please"}
        )
        check(
            status >= 400 and not await has_mood(sam),
            f"Alex cannot set Sam's mood (ENT-7, HTTP {status})",
        )
        status, _ = await ha.service(
            kid,
            "select",
            "select_option",
            {"entity_id": "select.frisky_sam_show_mood", "option": "on"},
        )
        check(
            status >= 400 and await ha.state(admin, "select.frisky_sam_show_mood") == "off",
            f"another household user cannot reveal Sam's mood (SC-60, HTTP {status})",
        )
        status, _ = await ha.service(
            kid, DOMAIN, "set_mood", {"partner": "Sam", "mood": "yes_please"}
        )
        check(
            status >= 400 and not await has_mood(sam),
            f"another household user cannot set Sam's mood (SC-60, HTTP {status})",
        )
        status, _ = await ha.service(
            admin, DOMAIN, "set_mood", {"partner": "Sam", "mood": "yes_please"}
        )
        check(
            status >= 400 and not await has_mood(sam),
            f"not even an admin can set Sam's mood (SRV-1, HTTP {status})",
        )
        for token, name in ((alex, "alex"), (sam, "sam")):
            status, _ = await ha.service(
                token,
                "select",
                "select_option",
                {"entity_id": f"select.frisky_{name}_count_matches", "option": "on"},
            )
            check(status == 200, f"{name} consents to statistics")

        print("No match → match → accepted")  # noqa: T201
        await ha.service(
            alex, "select", "select_option", {"entity_id": MOOD_ALEX, "option": "🔥 Yes please"}
        )
        check(await ha.state(sam, MOOD_ALEX) == "unknown", "Sam cannot see the mood")
        await ha.ws(sam, {"type": f"{DOMAIN}/set_own_mood", "mood": "just_cuddle", "minutes": 60})
        await asyncio.sleep(4)
        check(await ha.state(admin, RESULT) == "none", "a mood that does not fit is no match")
        view_alex, view_sam = await ha.own_view(alex), await ha.own_view(sam)
        assert view_alex is not None
        assert view_sam is not None
        check(view_alex["mood"]["mood_id"] == "yes_please", "Alex sees the own mood (SRV-4)")
        check(view_sam["partner_mood"] is None, "nothing about the other mood (PRIV-10)")
        check("yes_please" not in json.dumps(view_sam["mood"]), "Sam only gets the own mood")
        for token, who in ((kid, "another household user"), (admin, "a non-partner admin")):
            check(await ha.own_view(token) is None, f"{who} gets no own view (SRV-5)")
        check(not read_notifications(log), "nobody is notified without a match")

        await ha.ws(sam, {"type": f"{DOMAIN}/set_own_mood", "mood": "surprise_me", "minutes": 60})
        await asyncio.sleep(4)
        check(await ha.state(admin, RESULT) == "match", "moods that fit are a match")
        notes = read_notifications(log)
        check(
            sorted((n["service"], n["message"]) for n in notes)
            == [("mobile_app_alex", "It's a match 🔥"), ("mobile_app_sam", "It's a match 🔥")],
            "both receive the match",
        )
        check("title" not in notes[0], "notification has no title (NOTIF-11)")
        actions = {n["service"]: n["data"].get("actions", []) for n in notes}
        check(
            [a["title"] for a in actions["mobile_app_alex"]] == ["Accept", "Decline"],
            "match carries Accept / Decline",
        )
        await ha.ws(sam, {"type": f"{DOMAIN}/own_action", "action": "accept"})
        await asyncio.sleep(1)
        check(await ha.state(admin, ACCEPTED) == "off", "one yes is not enough")
        view_alex = await ha.own_view(alex)
        assert view_alex is not None
        check(view_alex["partner_accepted"], "Alex sees that Sam accepted (MATCH-16)")
        accept = {"action": actions["mobile_app_alex"][0]["action"]}
        path = "/api/events/mobile_app_notification_action"
        await ha.request("POST", path, admin, accept)
        await asyncio.sleep(1)
        check(await ha.state(admin, ACCEPTED) == "off", "an admin cannot answer for Alex")
        await ha.request("POST", path, alex, accept)  # what the phone of Alex sends
        await asyncio.sleep(1)
        check(await ha.state(admin, ACCEPTED) == "on", "match accepted by both")
        messages = [n["message"] for n in read_notifications(log)[2:]]
        check(
            messages
            == ["You're in. Just one more yes to go …", "Match confirmed", "Match confirmed"],
            "Sam's yes is confirmed, then 'Match confirmed' to both",
        )

        print("Statistics")  # noqa: T201
        status, stats = await ha.service(alex, DOMAIN, "get_statistics", {}, response=True)
        check(status == 200, "Alex can read statistics")
        result = stats["service_response"]
        check(result["matches_total"] == 1, "one match recorded")
        check(result["entries"][0]["response"] == "accepted", "response recorded")
        check("mood" not in json.dumps(result["entries"]), "log holds no moods (STAT-6)")
        status, _ = await ha.service(admin, DOMAIN, "get_statistics", {}, response=True)
        check(status >= 400, f"non-partner users cannot read statistics (STAT-12, HTTP {status})")

        print("Recorder database (README configuration)")  # noqa: T201
        await asyncio.sleep(2)
        leaks = database_leaks(config_dir)
        check(not leaks, f"no mood and no answer in the database (PRIV-7) {leaks or ''}")

        if restart_cmd:
            print("Restart persistence")  # noqa: T201
            process = await asyncio.create_subprocess_shell(restart_cmd)
            await process.wait()
            await asyncio.sleep(3)
            await ha.wait_until_up()
            for _ in range(60):
                status, _ = await ha.request("GET", f"/api/states/{ACCEPTED}", admin)
                if status == 200:
                    break
                await asyncio.sleep(1)
            check(await ha.state(admin, ACCEPTED) == "on", "accepted match survives restart")
            check(await ha.state(sam, MOOD_ALEX) == "unknown", "masking survives restart")
            status, stats = await ha.service(sam, DOMAIN, "get_statistics", {}, response=True)
            check(stats["service_response"]["matches_total"] == 1, "statistics survive restart")

        print("Message about a choice")  # noqa: T201
        for token in (alex, sam):
            await ha.ws(token, {"type": f"{DOMAIN}/set_own_mood", "mood": None})
            await ha.ws(token, {"type": f"{DOMAIN}/set_own_settings", "choice_push": True})
        await asyncio.sleep(3)
        for mood, expected in (
            ("not_tonight", []),
            ("yes_please", [("mobile_app_sam", "Your turn: pick your mood 😊")]),
        ):
            count = len(read_notifications(log))
            await ha.ws(alex, {"type": f"{DOMAIN}/set_own_mood", "mood": mood})
            await asyncio.sleep(3)
            new = [(n["service"], n["message"]) for n in read_notifications(log)[count:]]
            check(
                new == expected, f"{mood}: {len(expected)} message(s) to Sam (NOTIF-25, NOTIF-26)"
            )

    print("ALL CHECKS PASSED")  # noqa: T201


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8123")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--restart-cmd", help="shell command that restarts the instance")
    args = parser.parse_args()
    try:
        asyncio.run(run(args.url, args.config, args.restart_cmd))
    except E2EError as err:
        print(f"  ✗ {err}")  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
