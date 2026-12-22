# Architecture

> Status: **Implemented (v0.1)** · Describes the code as it exists.

## 1. Principles

1. **Pure core, thin adapter.** All decision logic (rules, evaluation, visibility, lifecycle decisions)
   lives in a pure Python package with no Home Assistant imports. Home Assistant–specific code only
   wires timers, storage, entities and notify calls to that core. This keeps the logic testable and
   easy to reason about for humans and AI agents.
2. **Spec first.** Every behaviour traces back to a requirement ID in [`docs/specification/`](specification/).
3. **Privacy by construction.** The real mood is only ever read through the visibility function
   (`PRIV-1`) or, for its owner, `own_view()` (`SRV-4`). Entities never access raw state directly.
4. **Follow Home Assistant conventions.** Config entries, `runtime_data`, translation keys,
   `has_entity_name`, quality-scale rules where applicable.

## 2. Planned repository layout

```text
ha-frisky/
├── custom_components/frisky/
│   ├── __init__.py            # setup/unload, services, notification-action listener
│   ├── manifest.json
│   ├── const.py
│   ├── options.py             # options <-> core settings, seed options
│   ├── config_flow.py         # config flow + options flow (CFG-*)
│   ├── coordinator.py         # adapter: state, storage, timers, effects, ownership checks
│   ├── notifier.py            # notify service calls, tags, actionable buttons
│   ├── services.py, services.yaml
│   ├── websocket.py           # the signed-in partner's own view and commands (SRV-4 … SRV-8)
│   ├── card.py                # serves and registers the dashboard card (CARD-1)
│   ├── frontend/              # the card: one JavaScript file, no build step
│   ├── schema.py              # probatio or voluptuous, whichever Home Assistant ships
│   ├── entity.py, select.py, sensor.py, binary_sensor.py, button.py
│   ├── strings.json, translations/{en,de}.json
│   └── core/                  # pure Python, no Home Assistant imports
│       ├── models.py          # value objects and effects
│       ├── defaults.py        # seed texts in 8 languages (I18N-7)
│       ├── rules.py           # moods, symmetric rules, evaluate() (MOOD-*, MATCH-1..6)
│       ├── engine.py          # state machine: commands, tick(), next_wakeup() (MATCH-*, NOTIF-*, LIFE-*)
│       ├── visibility.py      # visible_mood() (PRIV-1), own_view() (SRV-4)
│       ├── schedule.py        # durations, quiet hours, protection, reset (LIFE-*)
│       └── statistics.py      # match log and evaluation (STAT-*)
├── tests/
│   ├── core/                  # fast unit tests, 100 % branch coverage
│   ├── integration/           # pytest-homeassistant-custom-component
│   ├── card/                  # dashboard card in a real browser, invented data (Node.js)
│   └── e2e/                   # black-box test against a real Home Assistant instance
├── docs/
├── hacs.json, pyproject.toml, uv.lock
└── .github/workflows/         # hassfest, HACS, ruff, mypy, pytest, gitleaks
```

## 3. Components

```text
 ┌────────────┐  commands   ┌─────────────────────────────┐  Notify / Remove  ┌───────────┐
 │  Entities  │ ──────────▶ │      FriskyCoordinator      │ ────────────────▶ │ Notifier  │──▶ notify.*
 │  Services  │ ◀────────── │  one timer at next_wakeup() │                   └───────────┘
 │  App taps  │ visible_*() └──────────────┬──────────────┘
 └────────────┘                            │ pure calls (state in, state + effects out)
                                ┌──────────▼──────────┐        ┌─────────────────────────────────┐
                                │  core/engine.py     │        │ Store: .storage/frisky.<entry>  │
                                │  core/statistics.py │        │  and   frisky.<entry>.statistics │
                                └─────────────────────┘        └─────────────────────────────────┘
```

- **core/engine.py** is an immutable state machine. Commands (`set_mood`, `clear_mood`, `extend`, `respond`,
  `im_in`, `sanitize`) and `tick(now)` return a new `CoupleState` plus effects (`Notify`, `RemoveNotification`,
  `FireEvent`, `MatchLogged`). Debounce, expiry, reminders, clear-after-match, daily reset and quiet hours
  (hold, validate, collapse) are all decided here, so they are unit-tested without Home Assistant.
- **FriskyCoordinator** owns the current state, persists it, carries out effects and schedules exactly
  one timer at `engine.next_wakeup(state)`. It also enforces ownership (`SRV-1`, `ENT-7`) and exposes masked values.
- **Notifier** turns effects into notify service calls with tags and actionable buttons, and removes
  notifications with `clear_notification`.

## 4. Evaluation pipeline

```text
mood change ──▶ debounce timer ──▶ evaluate() ──▶ transition(old, new, episode)
expiry/reset/rules change ────────▶ evaluate() ──┘          │
                                                            ▼
                                        persist ─▶ update entities ─▶ fire event ─▶ notifier
```

## 5. Quality targets

| Area | Target |
|------|--------|
| Python | 3.13 and 3.14 (whatever supported Home Assistant releases ship) |
| Minimum HA version | 2025.4, set in `hacs.json` (ADR-0008) |
| Lint/format | `ruff` (HA core rule set) |
| Types | `mypy --strict` for `core/` |
| Tests | 100 % branch coverage for `core/`; every acceptance scenario automated |
| CI | `hassfest`, `hacs/action`, ruff, mypy, pytest |
| HA quality scale | Aim for Bronze rules from the start where applicable to custom integrations |
