# ADR-0006: Statistics via service response, not entities

- Status: Accepted
- Date: 2026-12-21

## Context

Couples want to evaluate when and how often they matched. Home Assistant entities and attributes are visible to every
user of the instance and are recorded in history, which would expose an intimate timeline to the whole household.

## Decision

Keep an opt-in match log in a separate Store, recorded only while both partners consent. Expose it exclusively through
the service `frisky.get_statistics` with a service response (callable by the partners and by automations) and through
an optional count-only summary notification. No statistics entities.

## Consequences

- Statistics stay out of the recorder, logbook and dashboards of other household members (STAT-13).
- Viewing requires a script, automation, the developer tools or the summary push; a comfortable view comes with the
  custom card (roadmap v1.0).
- Either partner can delete the log at any time (STAT-9).

## Alternatives considered

- Statistics sensors (e.g. `sensor.frisky_matches_this_month`) – visible and recorded for all users.
- Relying on the recorder history of `binary_sensor.frisky_match` – contradicts the recommended exclusion (PRIV-7).
