# Implementation status (v0.1)

> What the code does today compared with the specification. Update this file with every change.

## Verified

| Level | What | How |
|-------|------|-----|
| Unit | `core/` (rules, engine, visibility, schedule, statistics) | `tests/core`, 100 % branch coverage |
| Integration | config/options flow, entities, services, notifications, storage, ownership incl. other household users and other couples (SC-60) | `tests/integration` (pytest-homeassistant-custom-component), ≥ 95 % coverage |
| Dashboard card | dialog, waiting time, result, settings, invisibility, reconnect, layout at 320 px in all 8 languages | `tests/card` (headless Chrome, invented data) |
| End-to-end | real Home Assistant (2026.2.3 and 2026.12.3) in a container: onboarding, users, config flow, options flow, ownership (partner, household user, admin who is not a partner), no mood or answer in the recorder database with the README configuration, no match → match → accepted, own view per user, card delivery and texts, statistics, restart persistence, message about a choice | `tests/e2e/run_e2e.py` |

The behavioural acceptance scenarios are covered by automated tests, mostly in `tests/core` (named
`test_sc_xx_*`), the Home-Assistant-facing ones in `tests/integration`.

## Compatibility

Last checked: **2026-12-22**, 2026.10.4 and 2026.11.2 on 2026-12-23.

| Home Assistant | Python | Test plugin (`pytest-homeassistant-custom-component`) | Unit + integration tests | End-to-end (real instance) |
|----------------|--------|------------------------------------------------------|--------------------------|----------------------------|
| 2025.4.0 (minimum) | 3.13 | 0.13.232 | ✅ 305 passed, 1 skipped¹ (2026-12-22) | – |
| 2026.2.0 / 2026.2.3 | 3.13 | 0.13.313 | ✅ 237 passed, 1 skipped¹ | ✅ 2026.2.3 (earlier run) |
| 2026.10.4 (pinned in `uv.lock`) | 3.14 | 0.13.375 | ✅ 383 passed (2026-12-23) | – |
| 2026.11.2 | 3.14 | – | – | ✅ 2026-12-23 |
| 2026.12.3 (current stable) | 3.14 | – (no test plugin release yet) | – | ✅ 2026-12-22 |

¹ `test_schema_compat` only applies to releases with probatio and is skipped on older ones, as intended.

How to run it: `scripts/matrix.sh` (same rows as CI, one container per row) and `scripts/e2e.sh`.

- Older than 2025.4 is not supported: `AddConfigEntryEntitiesCallback` arrived in 2025.3, and 2025.3.0 can no longer
  be installed because one of its pinned dependencies was yanked.
- Operating system and hardware do not matter: no compiled code, no extra requirements, no OS access.
- Home Assistant switched from voluptuous to probatio after 2026.2; `schema.py` picks whichever is present.
- CI runs the matrix on every push and weekly (ADR-0008); the `latest` row picks up new releases automatically.
- Releases (CS-24): a pushed tag `vX.Y.Z` runs `release.yml` (version check, the same tests and validation, then the
  GitHub release). Steps in `CONTRIBUTING.md`.

## Implemented as specified

- Fixed entity IDs (ENT-9), no switch entities (ENT-10), setup hint (CFG-7), README voice assistants (DOC-3).

MOOD-1 … MOOD-9, MATCH-1, MATCH-2, MATCH-4 … MATCH-20, LIFE-1, LIFE-2, LIFE-4 … LIFE-24, NOTIF-1 … NOTIF-4, NOTIF-6 … NOTIF-9, NOTIF-11, NOTIF-12,
NOTIF-14 … NOTIF-16, NOTIF-19 … NOTIF-22, NOTIF-24 … NOTIF-26, ENT-1 … ENT-8, SRV-1 … SRV-8, PRIV-1 … PRIV-3, PRIV-5 … PRIV-11, PRIV-13, STORE-1 … STORE-5,
CFG-1 … CFG-19, I18N-1 … I18N-7, I18N-9 … I18N-14, STAT-1 … STAT-6, STAT-8 … STAT-19, DOC-1, DOC-2, LIFE-3, LIFE-13,
CARD-1 … CARD-13.

## Deviations and gaps

| Requirement | Status | Note |
|-------------|--------|------|
| NOTIF-10 configurable title | Partial | Messages are configurable; the title stays empty on purpose (NOTIF-11). |
| NOTIF-13 lock-screen options | Partial | `visibility: private` is sent (Android). iOS has no equivalent option. |
| CFG-14 help in the first setup | Partial | Home Assistant loads the script only once Frisky is set up. Until then the question mark opens the README. |
| I18N-8 native review | Open | UI and seed texts exist in en, de, es, fr, it, nl, pt, pl; es, fr, it, nl, pt, pl need a native speaker's review. |
| PRIV-4 diagnostics | Not yet | No diagnostics platform, so nothing can leak there. Planned for later (roadmap). |

Resolved in this version: duration presets on the dashboard (LIFE-3), up to three quiet windows per partner (LIFE-13),
UI in all eight languages (I18N-3), plural forms (I18N-12), gender-neutral
texts (I18N-13).

## Known platform behaviour

- When a partner tries to change the other partner's data through the **REST API**, Home Assistant up to 2026.2
  answers with HTTP 500 and logs a traceback for the `ServiceValidationError`; 2026.12 answers with HTTP 400. Either
  way the change is rejected; the frontend and WebSocket API show the translated message.
- Only administrators may fire events through the REST API. The Companion App fires
  `mobile_app_notification_action` inside Home Assistant, so this does not affect real use.
