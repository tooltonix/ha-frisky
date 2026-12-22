# ADR-0003: Masked entity states for privacy

- Status: Accepted
- Date: 2026-12-20

## Context

Home Assistant has no per-user entity permissions. Any value in the state machine is visible to all users,
the recorder and the logbook. A custom integration cannot exclude its entities from the recorder.

## Decision

Entities show the real mood only when the visibility rules allow it (`visible_state`, PRIV-1);
otherwise they show `hidden`. The shared outcome is always visible.

## Consequences

- Only values that are meant to be visible ever reach the recorder (PRIV-6).
- A partner cannot see their own mood on a dashboard while not sharing (PRIV-2). Accepted.
  *(Since ADR-0010 the own view shows it to them.)*
- `hidden` must be a valid select option (ENT-3).

## Alternatives considered

- Real states plus recorder exclusion only – relies on user configuration, leaks in the live dashboard.
- No entities at all, services only – poor usability, no dashboard integration.
