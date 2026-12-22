# ADR-0007: Rename the soft outcome from "hint" to "almost"

- Status: Superseded by [ADR-0009](0009-fixed-results-and-nudge.md) (naming)
- Date: 2026-12-21

## Context

The soft outcome (one partner keen, the other undecided) was called *hint*. In a walkthrough with the maintainer,
the term needed several explanations: "hint" sounds like a system message, not like "something might happen".
The German UI term "Hinweis" had the same problem.

## Decision

Rename the outcome to `almost` (UI: "Almost 😏" / "Fast-Match 😏"). The three results are now
*No match · Almost · Match*. Rule lists are renamed from `hints_with` to `almost_with`. Requirement IDs stay unchanged.
Additionally, user-facing texts must use a fixed plain vocabulary (I18N-11) and a plain-language concept page exists.

## Consequences

- The result scale explains itself; the README needs no glossary.
- Identifiers in spec, storage schema and future code use `almost`.

## Alternatives considered

- "Maybe" – collides with the mood *Maybe*.
- "Spark" / "Funke" – charming but needs explanation.
- Keep "hint" and explain it – failed the walkthrough.
