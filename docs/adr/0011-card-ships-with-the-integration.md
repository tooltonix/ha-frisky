# ADR-0011: The card ships with the integration and writes over WebSocket

- Status: Accepted (builds on ADR-0010)
- Date: 2026-12-22

## Context

Real use showed that 17 entities on a dashboard are too complicated, and that nobody can see their own mood there. The own
view (ADR-0010) delivers the data; a card has to show it and send changes back.

Existing services do not cover everything the card needs: there is none for *I'm in*, and the two settings are `select`
entities whose IDs users may rename. In addition, Home Assistant records every service call with its data, including the
chosen mood (PRIV-6), unless the user follows PRIV-7.

## Decision

1. The card is one plain JavaScript file in the integration, without a build step or libraries. The integration serves it and
   registers it with the frontend (CARD-1).
2. Three WebSocket commands act for the signed-in partner: `set_own_mood`, `own_action`, `set_own_settings` (SRV-7). As with
   `subscribe_own`, there is no parameter for a partner.
3. They call the coordinator directly, so no service call is fired and no mood reaches the recorder this way (SRV-8).
4. A separate page in the sidebar is not built: the card covers daily use.

## Consequences

- One step to set up: add the card to a dashboard. It works on both partners' phones and stays invisible for others.
- `frontend` and `http` become dependencies. Both are part of every normal Home Assistant installation.
- The recorder exclusion in the README is still needed: for entities, for the outcome and for notification buttons.
- Services and entities stay for automations and for people who build their own dashboard.
- The file has to work in the browsers Home Assistant supports; there is no translation to older JavaScript.

## Alternatives considered

- A separate card repository – a second download and version to keep in step.
- Lit with a bundler – more comfort for a larger card, but a build chain and packages to keep up to date.
- Calling the existing services – leaves the mood in the database of users who did not set up the exclusion.
