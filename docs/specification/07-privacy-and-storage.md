# 07 – Privacy and storage

> Status: **Draft**

Privacy is the core feature of Frisky. A design that leaks a "Not tonight" is a failed design.

## 1. Visibility rules

Each partner has these per-partner settings:

| Setting | Default | Meaning |
|---------|---------|---------|
| `share` | off | Reveal my mood to entities. Set by `select.frisky_<p>_show_mood`. |

And one per-couple setting:

| Setting | Default | Meaning |
|---------|---------|---------|
| `reciprocal_sharing` | on | A partner's mood is revealed only while the other partner also shares. |

Algorithm for the state of `select.frisky_<p>_mood`:

```text
visible_state(p):
    if not p.share:                                   return "hidden"
    if reciprocal_sharing and not other(p).share:     return "hidden"
    if p.mood is None:                                return "not_set"
    return label(p.mood)
```

`hidden` is an internal value; the entity reports it as *unknown* (`ENT-3`).

- **PRIV-1** Entity states and attributes MUST follow `visible_state`. The real mood MUST NOT appear anywhere else in the state machine.
- **PRIV-2** Because Home Assistant has no per-user entity permissions, `visible_state` is the same for every viewer — including the partner themself. A partner who does not share therefore cannot see their own active mood on a dashboard made of entities. The own view (`SRV-4`) shows it to them; the self confirmation (`NOTIF-15`) also does.
- **PRIV-3** Log messages MUST NOT contain mood names, mood IDs, or rules. Debug logs MAY contain outcomes.
- **PRIV-4** Diagnostics (`diagnostics.py`, if implemented) MUST redact moods, partner names and notify targets.
- **PRIV-5** While a mood is not shown, entities MUST look the same whether one is set or not: mood, expiry and duration are
  *unknown* in both cases. `not_set` appears only while the mood is shown (ADR-0014).
- **PRIV-13** *No hint about the moment.* Entities MUST NOT tell when a partner did something that is not shown: an unchanged state
  MUST NOT be written again (`last_reported`), and the response buttons MUST NOT show when they were pressed.
- **PRIV-10** The own view (`SRV-4`) MUST NOT contain the other partner's mood, expiry, settings or answer. Their
  display name is known from the setup and may appear. There are two exceptions: that the other partner accepted a match (`MATCH-16`),
  and their mood while it is shared
  under the rules of `visible_state`. A missing mood MUST look the same whatever the reason: not shared by one of the
  two, or by both. No match MUST look the same whether the other partner has no mood or one that does not fit.
- **PRIV-11** The own view MUST only be sent when its content has changed, so that nobody can tell from a message that the
  other partner just did something. A change by the other partner MUST NOT affect it before the evaluation (`LIFE-9`); a mood both show changes with the end of the waiting time (`LIFE-22`).
  Counts that change with the date (`STAT-19`) MUST be sent at midnight, not with the other partner's next action.
  The only message about a choice of the other partner is the one both asked for (`NOTIF-25`, `NOTIF-26`).
- **PRIV-12** *(withdrawn, ADR-0013)*

## 2. Recorder and history

- **PRIV-6** A custom integration cannot exclude its own entity states from the recorder. Masking (PRIV-1) ensures that
  no hidden mood reaches the database **through entity states**. Home Assistant itself, however, records every service
  call as a `call_service` event with its data, for example `select.select_option` with the chosen mood label or
  `frisky.set_mood` with the mood ID, and every tapped notification button as a
  `mobile_app_notification_action` event whose action ID names the partner and the answer. The integration cannot
  prevent this (confirmed in the end-to-end test); only the recorder exclusion in PRIV-7 does. The outcome (`sensor.frisky_result`, `binary_sensor.frisky_match`) and shared moods
  are still recorded, and the logbook and history are visible to every Home Assistant user of the household,
  which would reveal *when* matches happen.
- **PRIV-7** The README MUST recommend this recorder and logbook configuration to **all** users. Excluding
  `call_service` and `mobile_app_notification_action` means Home Assistant no longer stores *any* service call or
  notification button press in its database; nothing in the standard user interface uses them. The end-to-end test runs
  with exactly this configuration and checks that no mood and no answer reaches the database:

```yaml
recorder:
  exclude:
    entity_globs:
      - select.frisky_*
      - sensor.frisky_*
      - binary_sensor.frisky_*
      - switch.frisky_*
      - button.frisky_*
    event_types:
      - frisky_outcome_changed
      - frisky_match_accepted
      - call_service                    # holds the mood you pick on the dashboard
      - mobile_app_notification_action  # holds who tapped Accept / Decline

logbook:
  exclude:
    entity_globs:
      - select.frisky_*
      - sensor.frisky_*
      - binary_sensor.frisky_*
      - switch.frisky_*
      - button.frisky_*
```

- **PRIV-8** Inference by probing is an accepted limitation: a partner who changes their own mood repeatedly and watches the
  outcome can narrow down the other partner's mood. This is inherent to any matching mechanism. Debounce (`LIFE-9`) and
  sending each outcome notification only once per episode (`NOTIF-4`) slow it down; the threat model documents it.

- **PRIV-9** Responses to a match: a single acceptance is shown only in the other partner's own view (`MATCH-16`). When a match is declined, the partner
  who accepted can infer that the other declined. This is inherent with two people and accepted; texts stay neutral (`MATCH-15`).

## 3. Persistence

- **STORE-1** State MUST be persisted with Home Assistant's `helpers.storage.Store` under key
  `frisky.<config_entry_id>`, schema version `1`. The file lives in `<config>/.storage/`.
- **STORE-2** Configuration (moods, rules, settings) lives in the config entry `options`; runtime state lives in the Store.
- **STORE-3** Writes MUST be debounced via `Store.async_delay_save` (≤ 10 s) and flushed on shutdown.
- **STORE-4** Removing the config entry MUST delete all Frisky Store files, including the statistics store (`async_remove_entry`).
- **STORE-5** The optional match log lives in a separate Store `frisky.<config_entry_id>.statistics` (see [10](10-statistics.md)).
- **STORE-6** *(withdrawn)*

Runtime state schema (v1):

```json
{
  "partners": {
    "<partner_id>": {
      "mood_id": "yes_please",
      "default_duration_minutes": 15,
      "set_at": "2026-12-20T19:00:00+00:00",
      "expires_at": "2026-12-20T19:30:00+00:00",
      "share": false
    }
  },
  "outcome": "match",
  "outcome_since": "2026-12-20T19:01:00+00:00",
  "episode": {
    "<partner_id>": { "notified_match": true, "response": "none" }
  },
  "match_started_at": "2026-12-20T19:01:00+00:00",
  "response_result": null,
  "clear_after_match_at": null,
  "held_notifications": {
    "<partner_id>": [{ "type": "match", "created_at": "..." }]
  }
}
```

## 4. Threat model

| Actor | Protected? | Notes |
|-------|:----------:|-------|
| Other partner (via dashboard/entities) | ✅ | Core guarantee via masking and ownership checks (ENT-7). |
| Other partner (via the own view) | ✅ | Only the viewer's own data and the outcome, no hint about timing (PRIV-10, PRIV-11). |
| Other partner (probing via own mood) | ⚠️ | Partially possible, see PRIV-8. |
| Household members (logbook/history) | ✅ with PRIV-7 | Requires the recommended recorder/logbook exclusion. |
| Guests, children, wall tablets (seeing) | ✅ with DOC-1, ENT-8 | Hidden by default; conditional dashboard cards. A shared mood is readable by every account (PRIV-2). |
| Guests, children, other couples (changing) | ✅ | Only partners for their own data and automations may act (SRV-1, SC-60). See [household.md](../household.md). |
| Lock-screen observers | ✅ | Discreet default texts (NOTIF-11). |
| HA admin (changing) | ⚠️ | Rejected in Frisky (SRV-1), but can write an automation, which acts without a user. |
| HA admin with file or developer-tools access | ❌ | Can read `.storage/` and options. Out of scope. |
| Statistics read by the other partner | ✅ by design | Shared look back with consent of both; contains no moods or identities (STAT-6). |
| Backups | ❌ | Store and options are part of HA backups. Documented in README. |
| Remote parties | ✅ | No network traffic except the user's own notify services. |

## 5. Open questions

- **Q-PRIV-1** *(resolved by PRIV-5, ADR-0014)* Mask `not_set` as `hidden`.
- **Q-PRIV-2** Should the Store content be obfuscated/encrypted at rest? Low value against an admin (key would be local), so currently no.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
