# Roadmap

> Versions are intentions, not promises. Scope may move based on real-life feedback from the MVP.

## v0.1 – First version (done, not released yet)

1. Pure core (`core/`) with full unit tests for matching, visibility and scheduling.
2. Config flow and options flow: every page saves on its own, a help text with an example for every option.
3. Coordinator, Store, entities with fixed IDs (ENT-9, ENT-10) and services.
4. Fixed results for the default moods; rules only for moods you add yourself (MATCH-17, ADR-0009).
5. Notifier with quiet hours, *I'm in*, *Extend*, *Accept* and *Decline*.
6. Dashboard card, shipped and registered by the integration (ADR-0010 … ADR-0012).
7. Translations into eight languages, README, CI (hassfest, HACS validation, tests).

A separate sidebar panel was considered and dropped: the card covers daily use.

## Later – Comfort

- Actions on `match` notifications ("On my way", "Give me 20 min") – Q-NOTIF-2
- Snooze / "ask me again at …" – Q-LIFE-1
- Option to mask `not_set` – Q-PRIV-1
- Diagnostics with redaction

## Later – Atmosphere

- Configurable actions on `match` (scene, script, media) – alternatively documented automations based on `frisky_outcome_changed`
- Randomizer for *Surprise me*: user-maintained private idea list, one random pick per match
- Countdown ("upstairs in 30 min") with reminder and optional scene at the end
- Teaser messages (send a hint, reveal later)

## v1.0 – Polish

- CSV export of the match log (Q-STAT-1)
- Submission to the HACS default repository list
- Further translations
