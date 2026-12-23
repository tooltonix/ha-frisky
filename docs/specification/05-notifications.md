# 05 – Notifications

> Status: **Draft**

## 1. Delivery channel

- **NOTIF-1** Notifications MUST be sent through a Home Assistant `notify` service configured per partner
  (typically `notify.mobile_app_<device>` from the Home Assistant Companion App).
- **NOTIF-2** The integration MUST NOT use any external service of its own.
- **NOTIF-3** If a notify call fails, the error MUST be logged (without mood names) and the integration MUST continue. No retry in MVP.

## 2. Notification types

| Type | Trigger | Recipients | Actions |
|------|---------|------------|---------|
| `accept_pending` | Own *Accept* while the other has not responded (`NOTIF-19`) | The accepting partner only | – |
| `match` | Outcome transition to `match` | Both partners | *Accept*, *Decline* (`MATCH-9`) |
| `match_accepted` | Both partners accepted (`MATCH-11`) | Both partners | – |
| `match_declined` | A partner declined (`MATCH-12`) | The other partner only (`NOTIF-20`) | – |
| `match_ended` | A notified `match` ends through an active mood change (`NOTIF-6`) | Both partners | – |
| `partner_chose` | The other partner has picked a mood (`NOTIF-25`) | The partner without a mood only | – |
| `expiry_reminder` | `LIFE-10` | Owner of the mood only | *Extend* |
| `self_confirmation` | `NOTIF-15` | Owner of the mood only | – |

- **NOTIF-4** A `match` notification MUST be sent at most once per episode **and partner**.
  Delivery state is tracked per partner, because quiet hours can delay one partner's notification (`LIFE-17`).
- **NOTIF-5** *(withdrawn)*
- **NOTIF-6** A `match_ended` notification MUST only be sent to a partner who was told about the match (`match`, `accept_pending` or `match_accepted`)
  in the current episode, and only when the match ends through an active mood change by a partner. It MUST NOT be sent
  when the match ends by expiry or daily reset (`LIFE-19`), by `clear_after_match` (`LIFE-8`), or by a decline
  (`match_declined` is sent instead, `MATCH-12`).
- **NOTIF-7** Notifications MUST NOT state which partner caused a change or what either partner's mood is.
  ("Match ended" — not "Partner B changed to Not tonight").
- **NOTIF-8** The *Extend* action MUST use the Companion App actionable notification mechanism and be
  handled by the integration via the `mobile_app_notification_action` event. The action identifier MUST
  include the config entry ID so multiple couples cannot interfere.
- **NOTIF-9** `accept_pending`, `match`, `match_accepted`, `match_declined`, `match_ended` and `partner_chose` MUST share one `tag` per couple (`frisky_<entry_id>_outcome`), so each
  newer outcome notification replaces the previous one on the device. `expiry_reminder` and `self_confirmation` MUST
  share a second tag per couple and partner (`frisky_<entry_id>_<partner_id>_self`).

## 3. Content and discretion

- **NOTIF-10** Title and message of each type MUST be configurable in the options flow.
- **NOTIF-11** Default texts MUST be discreet, so a glance at a locked screen reveals nothing explicit. The default title
  MUST be empty – the integration name MUST NOT appear in notifications by default, because it reveals the purpose:

| Type | Default title | Default message (en) |
|------|---------------|----------------------|
| `accept_pending` | (empty) | You're in. Just one more yes to go … |
| `match` | (empty) | It's a match 🔥 |
| `match_accepted` | (empty) | Match confirmed |
| `match_declined` | (empty) | Not tonight after all 💤 |
| `match_ended` | (empty) | Maybe another time 💤 |
| `partner_chose` | (empty) | Your turn: pick your mood 😊 |
| `expiry_reminder` | (empty) | Your mood expires soon. |
| `self_confirmation` | (empty) | Your mood is set until {time}. |

Localized default messages: see [09 – Localization](09-localization.md#3-default-texts).

- **NOTIF-12** Default texts MUST be created in the Home Assistant language at setup time; afterwards they are user content.
- **NOTIF-24** *Simple placeholders.* The options MUST only offer plain placeholders: `{time}` in `self_confirmation`, and in the
  summaries `{matches}` (number and word in the right form, e.g. *1 match*, *3 matches*) and `{count}` (the number). An unknown
  placeholder or a stray brace MUST be reported at the field. Plural forms stored by 0.1.1 keep working; its untouched
  default texts are replaced (`CFG-13`). An emptied field brings the default text back.
- **NOTIF-13** The integration SHOULD send notifications with platform options that reduce lock-screen exposure
  where the Companion App supports it (e.g. Android `visibility: private`). Unsupported options MUST be omitted, not fail.

## 4. Clear, role-based notifications

These rules keep the number of notifications low and make every notification say what it means for the recipient.

- **NOTIF-17** *(withdrawn, ADR-0013)*
- **NOTIF-18** *(withdrawn, ADR-0013)*
- **NOTIF-23** *(withdrawn, ADR-0013)*
- **NOTIF-19** *Own acceptance is confirmed.* When a partner accepts and the other has not yet responded, the accepting
  partner's `match` notification MUST be replaced by `accept_pending` on their own device only. The other partner
  receives nothing (`MATCH-16`).
- **NOTIF-20** *No echo of one's own decline.* On a decline, only the **other** partner receives `match_declined`.
  The declining partner's notification MUST be removed (`NOTIF-21`).
- **NOTIF-21** *Remove instead of notify.* Whenever a match ends without a notification (silent end,
  `LIFE-19`; `clear_after_match`, `LIFE-8`; or for the declining partner, `NOTIF-20`), the integration MUST remove the
  outcome notification from the affected devices (Companion App `clear_notification` with the outcome tag). Removing
  is not a new notification and does not make a sound.

- **NOTIF-22** *Open the right page.* The couple MAY set `dashboard_path` (default: empty), a page of the same Home
  Assistant such as `/dashboard-us/mood`. Tapping any notification then opens it (Companion App `clickAction` on Android,
  `url` on iOS). Addresses of other servers MUST be refused.

- **NOTIF-25** *The other one has chosen.* If **both** partners have turned on `choice_push` (default **off**), a partner without a mood
  MUST get `partner_chose` once the other one's choice counts (`LIFE-22`, `LIFE-23`), so not for a cancelled one. It is sent
  once per mood: neither another mood nor a new duration sends it again. The own view MUST NOT tell whether the other partner turned it on.
- **NOTIF-26** `partner_chose` MUST NOT be sent for a mood that always means no, neither now nor later, so that a no looks like no mood.
  It MUST NOT be sent to a partner who has a mood: without a match it would tell them that the two do not fit. It MUST NOT name the
  mood or the partner (`NOTIF-7`). See ADR-0015.

Typical evening: who accepts first receives 3 notifications (*Match*, *You're in*, *Match confirmed*), the other partner
2 (*Match*, *Match confirmed*); each replaces the previous one on the device.

## 5. Self confirmation

- **NOTIF-15** Each partner MAY enable `self_confirmation` (default **off**). When enabled, setting, changing or
  extending one's own mood sends a notification to that partner only, confirming that a mood is active and until when.
  This addresses `PRIV-2`: a partner who does not share cannot see their own mood in an entity.
- **NOTIF-16** The default self-confirmation text MUST NOT contain the mood name (lock-screen discretion). A `{mood}`
  placeholder MAY be added by the user; `{time}` is the local expiry time.

## 6. Event bus

- **NOTIF-14** On every outcome change the integration MUST fire the event `frisky_outcome_changed` with
  data `{entry_id, from, to}` only — no moods, no partner identities. This enables user automations
  (e.g. dimming lights on `match`) without exposing private data.

## 7. Open questions

- **Q-NOTIF-1** *(withdrawn)*
- **Q-NOTIF-2** Should `match` carry actions such as "On my way" / "Give me 20 min"? Candidate for a later version.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
