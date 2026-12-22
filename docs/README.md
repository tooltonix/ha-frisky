# Frisky documentation

This folder is the **single source of truth** for Frisky's behaviour. Code follows the docs, not the other way round.

| Path | Purpose |
|------|---------|
| [`concept.md`](concept.md) | **Start here.** How Frisky works, in plain words, for everyone. |
| [`household.md`](household.md) | Families and other people at home: who can see and change what, in plain words. |
| [`specification/`](specification/) | Normative requirements with stable IDs (start with [00 – Overview](specification/00-overview.md)). |
| [`acceptance-scenarios.md`](acceptance-scenarios.md) | Given/When/Then scenarios; each becomes an automated test. |
| [`architecture.md`](architecture.md) | Planned code structure, components and quality targets. |
| [`adr/`](adr/) | Architecture decision records (why things are the way they are). |
| [`guidelines/security.md`](guidelines/security.md) | Security rules for humans and AI agents (`SEC-*`). |
| [`guidelines/coding-standards.md`](guidelines/coding-standards.md) | Python and Home Assistant coding standards (`CS-*`). |
| [`guidelines/issue-tracking.md`](guidelines/issue-tracking.md) | Filing, labelling and linking issues to the docs (`IT-*`). |
| [`roadmap.md`](roadmap.md) | Planned versions and features. |

## Status

| Document | Status |
|----------|--------|
| Specification 00–10 | Draft |
| Acceptance scenarios | Draft |
| Architecture | Draft |
| ADR-0001 … 0012 | Accepted (0007 superseded by 0009) |
| Guidelines | Draft |

## Changing the specification

1. Edit the relevant document; keep requirement IDs stable, add new IDs at the end of a section.
2. Update affected acceptance scenarios.
3. If the change is a design decision with trade-offs, add an ADR.
4. Note the change in [`CHANGELOG.md`](../CHANGELOG.md) under *Unreleased*.
5. Resolve or add *Open questions* in the affected document.
