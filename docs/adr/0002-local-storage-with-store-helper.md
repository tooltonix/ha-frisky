# ADR-0002: Local persistence with the Store helper

- Status: Accepted
- Date: 2026-12-20

## Context

Runtime state (active moods, expiry, outcome, episode flags, held notifications) must survive restarts (LIFE-6)
and must not leak through entity restore caches.

## Decision

Persist runtime state with `homeassistant.helpers.storage.Store` (key `frisky.<entry_id>`, versioned schema).
Configuration stays in config entry options. Entities do not use `RestoreEntity`.

## Consequences

- Local only (G-4), versioned migrations available.
- Data is readable by HA admins and included in backups (documented, see threat model).

## Alternatives considered

- `RestoreEntity` – would store real values in the restore cache if an entity ever held them.
- External database – unnecessary complexity, violates G-4 spirit.
