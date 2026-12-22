# 00 – Overview

> Status: **Draft** · Phase: **Planning (no code yet)** · Applies to: MVP (v0.1)

## 1. Purpose

Frisky is a custom integration for [Home Assistant](https://www.home-assistant.io/) that lets
two partners privately signal how they feel about intimacy at a given moment. Each partner sets
a *mood*. When the two moods are compatible, both partners receive a discreet push notification.
Incompatible moods are never revealed to the other partner unless that partner chooses to share.

The core promise is **"you only find out when it's mutual"**.

## 2. Goals

| ID   | Goal |
|------|------|
| G-1  | Let each partner set a mood quickly from a phone or dashboard. |
| G-2  | Notify both partners only when their moods match (or nudge the undecided one, see *nudge*). |
| G-3  | Never expose a partner's mood unless that partner has opted in to sharing. |
| G-4  | Keep all data local to the Home Assistant instance. No cloud, no third-party service. |
| G-5  | Be fully configurable through the Home Assistant UI (no YAML required). |
| G-6  | Ship neutral, family-safe defaults so the project is suitable for public distribution via HACS. |
| G-7  | Keep the design extensible for later features (scenes, randomizer, custom card). |
| G-8  | Be understandable without documentation: plain words, few settings, sensible defaults (`I18N-11`, `CFG-5`). |

## 3. Non-goals (MVP)

- More than two partners per configuration entry.
- Any explicit or adult content in code, defaults, documentation or screenshots.
- Triggering devices, scenes or music (planned, see [roadmap](../roadmap.md)).
- A custom Lovelace card (planned).
- Inclusion in Home Assistant Core. Distribution target is HACS.
- Protection against a Home Assistant administrator reading raw data (see [07 – Privacy](07-privacy-and-storage.md)).

## 4. MVP scope

1. Setup of exactly two partners via a config flow.
2. A user-editable list of moods (name, optional emoji, order, blocking flag; match and nudge rules for custom moods).
3. Symmetric match evaluation with three outcomes: `none`, `nudge`, `match`.
4. Push notifications on `nudge`, on `match`, and when a notified match ends.
5. Mood lifetime: selectable duration, optional daily reset time, optional clear-after-match.
6. Expiry reminder with an *Extend* action; per-partner default duration; match protection (`LIFE-18`).
7. *Accept* / *Decline* on a match, with "Match accepted" / "Match declined" notifications (`MATCH-9` …).
8. Per-partner quiet hours (notifications are held, not dropped).
9. Debounce of rapid mood changes.
10. Per-partner sharing opt-in, optional reciprocity rule.
11. Entities for dashboards, with masked states when a mood is not shared.
12. Local persistence that survives restarts.
13. Optional match statistics with consent of both partners, retention and deletion (see [10 – Statistics](10-statistics.md)).
14. English as source language plus translations for widely used languages (see [09 – Localization](09-localization.md)).

## 5. Document map

New here? Read [How Frisky works – in plain words](../concept.md) first.

| Document | Content |
|----------|---------|
| [01 – Glossary](01-glossary.md) | Terms used throughout the specification. |
| [02 – Moods](02-moods.md) | Mood model, defaults, validation. |
| [03 – Matching](03-matching.md) | Rule model and outcome evaluation algorithm. |
| [04 – Lifecycle](04-lifecycle.md) | Duration, expiry, reset, quiet hours, debounce. |
| [05 – Notifications](05-notifications.md) | When, to whom and with what content notifications are sent. |
| [06 – Entities and services](06-entities-and-services.md) | Public Home Assistant interface. |
| [07 – Privacy and storage](07-privacy-and-storage.md) | Visibility rules, persistence, threat model. |
| [08 – Configuration flow](08-configuration-flow.md) | Setup and options UI. |
| [09 – Localization](09-localization.md) | Languages and translation keys. |
| [10 – Statistics](10-statistics.md) | Optional match log, evaluation and summary notification. |
| [11 – Dashboard card](11-dashboard-card.md) | The card for daily use: own mood, result, settings. |
| [Acceptance scenarios](../acceptance-scenarios.md) | Given/When/Then scenarios derived from this spec. |
| [Architecture](../architecture.md) | Planned code structure and components. |
| [Decisions (ADR)](../adr/) | Architecture decision records. |

## 6. Requirement notation

- Requirements use IDs such as `MOOD-3` or `NOTIF-7`. IDs are stable; do not renumber.
  Retired requirements are marked **(withdrawn)** instead of being deleted.
- Keywords **MUST**, **MUST NOT**, **SHOULD**, **MAY** follow [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).
- Open questions are listed at the end of each document under *Open questions* with IDs `Q-<area>-<n>`.
