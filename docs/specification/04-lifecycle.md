# 04 – Mood lifecycle

> Status: **Draft**

A mood is only meaningful for a limited time. This document defines how long a mood stays active,
how it ends and how timing interacts with notifications.

## 1. Duration and expiry

- **LIFE-1** Every active mood MUST have an expiry timestamp (`expires_at`, timezone-aware, UTC in storage).
- **LIFE-2** When setting a mood, the partner MAY choose a duration. If none is chosen, **that partner's own**
  `default_duration` MUST be used. Each partner configures it separately. Default: **15 minutes**. Allowed range: 15 minutes – 24 hours.
- **LIFE-3** The integration MUST offer duration presets in the UI: a per-partner select
  `select.frisky_<p>_mood_duration`.
  Default presets: `15 min`, `30 min`, `1 h`, `2 h` (configurable in minutes under *Advanced*), plus the partner's default
  duration, plus `until reset time` when a daily reset is configured.
  - Chosen while a mood is active, the duration MUST apply to that mood at once, counted from now (no debounce, the
    outcome does not change). During a match it MUST NOT shorten the mood (`LIFE-18`).
  - Chosen while no mood is active, it applies to the next mood set on the dashboard.
  - A choice belongs to one mood only. The select shows it while that mood runs; when another mood is set or the mood
    ends, the default duration MUST be preselected again.
- **LIFE-4** Setting the same or another mood again MUST restart the expiry from *now*, except on the card without a new
  duration (`LIFE-21`).
- **LIFE-5** When `expires_at` is reached, the mood MUST become unset and the outcome MUST be re-evaluated immediately (no debounce).
- **LIFE-6** Expiry timers MUST survive Home Assistant restarts. On startup, moods whose `expires_at` lies in the past MUST be treated as expired without sending notifications for the expiry itself. A match that ended this way ends silently (`LIFE-19`).

## 2. Daily reset

- **LIFE-7** The couple MAY configure a `daily_reset_time` (local time, e.g. `06:00`). At that time all
  active moods MUST be cleared. Disabled by default.
  If enabled, the preset `until reset time` sets `expires_at` to the next occurrence of that time.
  If disabled, the preset `until reset time` MUST NOT be offered.

## 3. Clear after match

- **LIFE-8** The couple MAY configure `clear_after_match_minutes` (0 = disabled, default 0, max 720).
  If enabled, both moods MUST be cleared that many minutes after the outcome became `match`.
  Clearing MUST NOT trigger a match-ended notification (the episode is considered fulfilled).
  If the outcome leaves `match` before the timer fires, the timer MUST be cancelled.

## 4. Debounce

- **LIFE-9** After a mood is set or cleared by a partner, outcome evaluation MUST wait
  `debounce_seconds` (default **60**, range 0–300). Further changes during the wait restart the timer.
  Only the state after the wait counts.

## 5. Expiry reminder

- **LIFE-10** If enabled (`expiry_reminder_minutes`, default **30**, 0 = disabled), the partner MUST be
  reminded that many minutes before their mood expires, with an *Extend* action (see `NOTIF-8`).
- **LIFE-11** The reminder MUST NOT be sent if the mood is blocking, if the current outcome is `match`,
  or if the remaining duration at the time of setting is not longer than the reminder lead time (so with the
  defaults, a mood of 15 or 30 minutes has no reminder).
- **LIFE-12** *Extend* MUST add the partner's `default_duration` (or the duration given to the service) to the current
  expiry, up to 24 hours from now, and re-schedule the reminder. It never shortens a mood.

## 6. Quiet hours

- **LIFE-13** Each partner MAY configure quiet hours as one or more windows (start time, end time,
  weekdays); the options UI offers up to three per partner. Windows MAY span midnight. Disabled by default.
- **LIFE-14** Notifications to a partner during their quiet hours MUST be held, not dropped.
- **LIFE-15** At the end of the window, a held notification MUST be delivered only if it is still valid:
  - match notifications: the outcome is still `match`, no response result exists yet and the recipient has not
    responded already (otherwise `accept_pending` is the relevant one);
  - `match_accepted` / `match_declined`: always delivered (they describe a final result of the episode);
  - match-ended notifications: delivered only if the corresponding match notification was delivered;
  - expiry reminders: the mood is still active and not yet expired.
- **LIFE-16** Multiple held notifications MUST be collapsed into the single most relevant one
  (priority: match_declined > match_accepted > match > accept_pending > match-ended > expiry reminder).
- **LIFE-17** Quiet hours affect only the partner they belong to. The other partner MAY receive their
  notification immediately.

## 7. Match duration

When moods are set at different times, the match only exists while both are active. Without protection, the earlier
mood could expire shortly after the match push. These rules prevent that.

- **LIFE-18** *Match protection:* when the outcome becomes `match`, every active mood MUST be extended so that
  `expires_at ≥ match_started_at + match_hold`. The same applies when a match is accepted (`MATCH-11`), counted from
  the acceptance. `match_hold` is a per-couple setting, default **30 minutes**, range 0–12 hours (0 = disabled).
  Moods that already expire later are not shortened. The own view MUST say when the end of a mood was moved by a match
  (`mood.extended`), until the partner chooses a duration again.
- **LIFE-19** *Silent end:* if a match ends because a mood expires (`LIFE-5`, `LIFE-6`) or because of the daily reset
  (`LIFE-7`), no `match_ended` notification MUST be sent. `match_ended` is reserved for an active change of a mood by a
  partner (set, change or clear).
- **LIFE-20** *End of a match:* a match ends with the first of the two moods, or earlier by `clear_after_match` or the daily
  reset. Both own views MUST show that time (`match_until`). It inherently tells when the first mood ends, but not whose.
  It MUST NOT change before the evaluation when a partner chooses again (`PRIV-11`).
- **LIFE-21** *Keep the end:* when a mood runs and a partner picks another one on the card without choosing a duration, the end
  MUST stay as it is. Picking the same mood without a duration changes nothing.

Example: partner A sets `yes_please` at 18:00 (2 h → 20:00), partner B sets `yes_please` at 19:50 (2 h → 21:50).
With `match_hold` = 30 min, the match starts at 19:51 and A's mood is extended to 20:21. The match lasts until 20:21 and then ends
without a push, unless one of them extends or changes their mood earlier.

## 8. Open questions

- **Q-LIFE-1** Should the partner be able to snooze a mood ("ask me again at 22:00") instead of only setting it? Candidate for a later version.
- **Q-LIFE-2** Should quiet hours optionally reuse an existing HA schedule helper instead of own windows?

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
