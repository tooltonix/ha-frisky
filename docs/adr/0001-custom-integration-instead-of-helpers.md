# ADR-0001: Custom integration instead of helpers and blueprints

- Status: Accepted
- Date: 2026-12-20

## Context

The feature could be built with `input_select` helpers, template sensors and an automation blueprint.
Helpers expose their real state to every user, in history and in the logbook. Privacy (G-3) is the core feature.

## Decision

Build a custom integration distributed via HACS.

## Consequences

- Real moods can be kept in private storage and exposed only through masked entities (PRIV-1).
- Configuration through a UI flow is possible (G-5).
- Higher implementation and maintenance effort than a blueprint.

## Alternatives considered

- Helpers + blueprint – leaks moods via state machine, history and logbook.
- Add-on with own web UI – heavier, needs separate auth, does not integrate with dashboards.
