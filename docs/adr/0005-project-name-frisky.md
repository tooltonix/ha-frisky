# ADR-0005: Project name "Frisky"

- Status: Accepted
- Date: 2026-12-22

## Context

The project needs a name that is playful, hints at its purpose, stays acceptable for a public HACS listing and is
short enough for entity IDs.

## Decision

Name the project **Frisky** ("Frisky for Home Assistant" where the context is not clear).

| Item | Value |
|------|-------|
| Display name | Frisky |
| Repository | `ha-frisky` |
| Integration domain / package | `frisky` |
| Entity ID prefix | `<platform>.frisky_…` |
| Events, services, storage keys | `frisky_…`, `frisky.…` |

## Consequences

- One short word: easy to say, type and remember, and entity IDs stay short.
- The name is suggestive, so it MUST NOT appear in notifications by default (empty default title, `NOTIF-11`).
- "Home Assistant" is only used to say what Frisky works with. The README MUST state that this is an independent
  community project (`DOC-2`).
- Defaults, docs and screenshots stay family-safe (G-6).
