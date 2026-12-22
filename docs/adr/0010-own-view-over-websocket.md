# ADR-0010: The own view goes over WebSocket, not through entities

- Status: Accepted (refines ADR-0003 and ADR-0006; the parts about nudges are gone, see [ADR-0013](0013-match-or-no-match.md))
- Date: 2026-12-22

## Context

Entity states are the same for every viewer (ADR-0003). As a result, a partner who does not share cannot see the mood
they set themselves (PRIV-2), and statistics are only reachable through a service response (ADR-0006). In real use both
were the most confusing points: "I must be able to see my own mood."

Home Assistant's WebSocket API knows which user is signed in on a connection. The dashboard already uses it.

## Decision

1. One WebSocket command, `frisky/subscribe_own`, sends the signed-in partner their own view and keeps it
   up to date (SRV-4 … SRV-6).
2. The command has no parameter for a partner. Everybody else is rejected, administrators included.
3. The view contains nothing about the other partner beyond the outcome. A nudge is only in the view of the partner
   it is meant for (PRIV-12).
4. A message is only sent when the own view has changed, because an extra message would reveal that the other partner
   just did something (PRIV-11).
5. Entities stay as they are, for automations.

## Consequences

- The planned dashboard card can show the own mood, the remaining time and the statistics without weakening the
  masking of entities. Nothing of this reaches the state machine, the recorder or the logbook.
- `sensor.frisky_result` still shows `nudge` to every viewer. Only the own view hides it from the keen partner.
- The engine remembers whom a nudge is for (`nudged` in the stored state).
- With debug logging for Home Assistant's own `websocket_api`, messages end up in the log. Only administrators can turn
  that on, and they can read the storage files anyway (threat model in `07`).

## Alternatives considered

- Entities per partner with the real mood – visible to everybody and recorded.
- A one-time request instead of a subscription – the card would have to poll, and would show old data.
- An error-free empty answer for other users – hides mistakes in the dashboard, protects nothing extra.
