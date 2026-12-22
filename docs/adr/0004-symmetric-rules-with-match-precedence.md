# ADR-0004: Symmetric rules with match precedence

- Status: Accepted
- Date: 2026-12-20

## Context

Users configure which moods are compatible. Asymmetric rules ("A's X matches B's Y, but not vice versa")
are confusing and lead to situations where the result depends on who set which mood.

## Decision

Rules are symmetric and automatically mirrored (MATCH-2). A pair can only have one rule type; `match`
wins over `almost` (MATCH-3). A blocking mood overrides everything (MATCH-6).

## Consequences

- Evaluation is order-independent and simple (MATCH-5).
- Partners cannot have different personal rule sets. Accepted for MVP.

## Alternatives considered

- Numeric levels with a threshold – simpler UI, but cannot express "maybe + maybe = nothing" or custom pairings.
- Full N×N matrix editor – expressive but awkward in HA options flows.
