# Issue tracking

> How bugs, feature requests and spec feedback are filed, labelled and linked to the documentation.

GitHub Issues are the tracker. The documentation links to issues **per area**, so every spec document shows which
open bugs, requests and discussions concern it.

## 1. Filing

- **IT-1** Issues are created through the issue forms in `.github/ISSUE_TEMPLATE/`:
  bug report, feature request, specification feedback, translation. Blank issues are disabled.
- **IT-2** Privacy leaks and leaked credentials are **never** filed publicly; they go through private security reporting ([SECURITY.md](../../SECURITY.md)).
- **IT-3** Issues contain no personal data or secrets ([security guidelines](security.md)). Maintainers edit or hide offending content immediately.

## 2. Labels

Labels are defined in [`.github/labels.yml`](../../.github/labels.yml). Every issue has exactly one `type:` label,
at least one `area:` label and one `status:` label.

| Area label | Spec document |
|------------|---------------|
| `area: moods` | [02 – Moods](../specification/02-moods.md) |
| `area: matching` | [03 – Matching](../specification/03-matching.md) |
| `area: lifecycle` | [04 – Lifecycle](../specification/04-lifecycle.md) |
| `area: notifications` | [05 – Notifications](../specification/05-notifications.md) |
| `area: entities` | [06 – Entities and services](../specification/06-entities-and-services.md) |
| `area: privacy` | [07 – Privacy and storage](../specification/07-privacy-and-storage.md) |
| `area: config-flow` | [08 – Configuration flow](../specification/08-configuration-flow.md) |
| `area: localization` | [09 – Localization](../specification/09-localization.md) |
| `area: statistics` | [10 – Statistics](../specification/10-statistics.md) |
| `area: ci` | [Coding standards](coding-standards.md) |

## 3. Linking

- **IT-4** Issue → docs: issues name the affected IDs (`MATCH-6`, `SC-10`, `Q-NOTIF-1`, `ADR-0003`) in the form field *IDs*.
- **IT-5** Docs → issue: when an issue is accepted, it is added to the **Related issues** section at the end of the matching
  spec document, one line per issue:

  ```markdown
  - #12 – Nudge sent during quiet hours (LIFE-14, SC-10) – open
  ```

  Status values: `open`, `fixed in vX.Y.Z`, `wontfix`. Closed entries stay for traceability.
- **IT-6** Open questions that turn into issues get the issue number appended:
  `**Q-NOTIF-1** … (→ #15)`.
- **IT-7** Commits and pull requests reference issues with GitHub keywords: `Closes #12` (fixes), `Refs #12` (related).
- **IT-8** A bug fix that changes specified behaviour also updates the spec, the scenarios and the CHANGELOG in the same PR.

## 4. Lifecycle

```text
new issue ─▶ status: triage ─▶ status: accepted ─▶ PR "Closes #n" ─▶ closed
                    │                                   │
                    └─▶ status: wontfix (with reason)   └─▶ Related issues entry → "fixed in vX.Y.Z"
```

- **IT-9** Accepted issues planned for a release get the GitHub milestone of that version (`v0.1`, `v0.2`, …), matching the [roadmap](../roadmap.md).
