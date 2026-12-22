# 10 – Match statistics

> Status: **Draft** · Optional feature, part of the MVP, **off by default**.

Couples may want to look back on when and how often they had a match. This document defines an opt-in match log
and its evaluation without weakening the privacy guarantees of [07 – Privacy and storage](07-privacy-and-storage.md).

## 1. Consent

- **STAT-1** Statistics MUST be disabled by default.
- **STAT-2** Recording MUST only happen while **both** partners have given consent. Each partner controls their own
  consent via `select.frisky_<p>_count_matches` (ownership rule `ENT-7` applies).
- **STAT-3** If either partner withdraws consent, recording MUST stop immediately; an ongoing entry is closed with the
  current time and `end_reason: recording_stopped`. Existing entries are kept until
  deleted (`STAT-9`) or until they exceed the retention period (`STAT-8`).
- **STAT-4** Turning consent on MUST NOT record anything retroactively.

## 2. What is recorded

- **STAT-5** For each match episode, the log MUST store exactly:

  | Field | Type | Description |
  |-------|------|-------------|
  | `started_at` | timestamp (UTC) | When the outcome became `match` (after debounce). |
  | `ended_at` | timestamp (UTC) or `null` | When the outcome left `match`; `null` while ongoing. |
  | `response` | `accepted`, `declined` or `none` | Response result of the episode (`MATCH-10` … `MATCH-12`); never who responded. |
  | `responded_at` | timestamp (UTC) or `null` | When the response result was reached. |
  | `end_reason` | `changed`, `expired`, `reset`, `cleared_after_match`, `declined`, `recording_stopped` | How the match ended, or that recording stopped while it was ongoing. |

- **STAT-6** The log MUST NOT contain moods, mood IDs, rules, partner identities, or which partner caused a change.
  The purpose is a shared look back, not a record that one partner could use against the other.
- **STAT-7** *(withdrawn, ADR-0013)* Entries for nudges from v0.1.0 are dropped when the log is loaded.

## 3. Retention and deletion

- **STAT-8** Entries older than `statistics_retention_days` (default **365**, range 30–1825) MUST be deleted
  automatically, checked at least once per day.
- **STAT-9** Either partner MUST be able to delete the whole log at any time via `frisky.clear_statistics`.
  Deletion is immediate and irreversible and MUST NOT require the other partner's consent.
- **STAT-10** Removing the config entry MUST delete the statistics store (`STORE-4`).

## 4. Evaluation

- **STAT-11** The service `frisky.get_statistics` MUST return (as a service response, `SupportsResponse.ONLY`):

  | Key | Content |
  |-----|---------|
  | `period` | Requested range (`from`, `to`). |
  | `matches_total` | Number of matches in the range. |
  | `matches_per_week` / `matches_per_month` | Counts per ISO week / calendar month. |
  | `by_weekday` | Counts per weekday (Mon–Sun). |
  | `by_hour` | Counts per local hour of `started_at` (0–23). |
  | `average_duration_minutes` | Mean of `ended_at − started_at` for completed matches. |
  | `accepted_total` / `declined_total` | Matches accepted by both / declined. |
  | `acceptance_rate` | `accepted_total / matches_total` (0–1). |
  | `last_match_at` | Timestamp of the most recent match. |
  | `entries` | List of log entries in the range (`started_at`, `ended_at`, `response`, `responded_at`, `end_reason`), local time. |

  Parameters: `from`, `to` (dates, optional; default: last 30 days), `include_entries` (default `true`).
- **STAT-12** `frisky.get_statistics` and `frisky.clear_statistics` follow the caller rules of `SRV-1`: allowed for the
  two partners and for calls without a user context (automations, scripts). Calls by other HA users MUST be rejected.
- **STAT-13** Statistics MUST NOT be exposed as entities or entity attributes (household visibility, `PRIV-6`).
- **STAT-19** The own view (`SRV-4`) contains `last_7_days` and `last_30_days` (including today), each with the number of
  `matches` and how many were `accepted`, and only while **both** partners consent (`STAT-2`). No times and no entries. *Accepted* counts matches both
  partners accepted, however they ended. The dialog MUST say so, MUST say that only matches count that began while both had
  counting on, and MUST show a friendly sentence instead of zeros while there is nothing to show.

## 5. Summary notification

- **STAT-14** The couple MAY enable a periodic summary (`statistics_summary`: `off` (default), `weekly`, `monthly`).
  It is sent to both partners on Monday / the 1st of the month at a configurable local time (default 10:00),
  respecting quiet hours (`LIFE-13`–`LIFE-17`).
- **STAT-15** The summary MUST only contain counts (e.g. "This month: 6 matches 🔥"), never times of individual matches,
  so a glance at the lock screen reveals little. Texts are configurable (`NOTIF-10`); seed texts in [09](09-localization.md).
- **STAT-16** No summary is sent for a period with zero matches.

## 6. Privacy notes

- **STAT-17** The statistics store is a separate file (`frisky.<entry_id>.statistics`), so it can be excluded from or
  inspected in backups independently. It is readable by HA administrators like all Frisky data (threat model in `07`).
- **STAT-18** Log messages MUST NOT contain statistics values (`PRIV-3`); diagnostics MUST redact them (`PRIV-4`).

## 7. Open questions

- **Q-STAT-1** CSV export of the log: how to deliver a file without exposing it (`/config/www` is reachable without login)? Deferred.
- **Q-STAT-2** *(resolved by I18N-12)* Plural handling in summary texts.
- **Q-STAT-3** *(resolved by STAT-19)* Statistics in the dashboard card.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
