# 03 – Matching

> Status: **Draft**

## 1. Rule model

A rule connects two moods `x` and `y` with a type `match` or `nudge`. Internally the rule set is a
symmetric relation `R ⊆ M × M × {match, nudge}`.

- **MATCH-1** The rule set MUST be derivable from the `matches_with` and `nudge_with` lists of all moods.
- **MATCH-2** Rules MUST be symmetric. When the user adds `y` to `x.matches_with`, the integration MUST add `x` to `y.matches_with` (same for `nudge_with`). Removing works the same way.
- **MATCH-3** A pair `(x, y)` MUST NOT be both `match` and `nudge`. If the user configures both, `match` takes precedence and the `nudge` entry MUST be removed on save.
- **MATCH-4** Self-rules (`x` with `x`) are allowed.
- **MATCH-17** *Fixed results.* Rules between two built-in moods (`not_tonight`, `maybe`, `yes_please`, `surprise_me`,
  also after renaming) are fixed as in [02 – Moods, §3](02-moods.md#3-default-mood-set) and MUST NOT be configurable;
  stored rules between them MUST be ignored. A built-in mood the user marked as blocking has no rules (`MATCH-6`).
  The options flow MUST offer only custom moods as rule partners of a built-in mood and MUST omit the rule fields if
  there are none. Pairs with a custom mood stay configurable.

## 2. Outcome evaluation

Input: the active mood of partner A (`a`, or `unset`) and of partner B (`b`, or `unset`).

```text
evaluate(a, b):
    if a is unset or b is unset:          return none
    if a.blocks_all or b.blocks_all:      return none
    if (a, b, match) in R:                return match
    if (a, b, nudge) in R:               return nudge
    return none
```

- **MATCH-5** Evaluation MUST be a pure, deterministic function of the two active moods and the rule set.
- **MATCH-6** A blocking mood MUST override every rule, regardless of the other partner's mood.
- **MATCH-7** The outcome MUST be re-evaluated whenever an active mood changes, expires or is cleared,
  and whenever the rule set changes. Mood changes are subject to debounce (`LIFE-9`); expiry and rule changes are not.
- **MATCH-8** The evaluation result and timestamps of outcome changes MUST be persisted (see [07](07-privacy-and-storage.md)).

## 3. Outcome transitions

| From → To | Meaning | Notification (see [05](05-notifications.md)) |
|-----------|---------|-----------------------------------------------|
| none → nudge | New nudge episode | Nudge notification to the undecided partner, or to both if both are (`NOTIF-17`) |
| none → match | New match episode | Match notification |
| nudge → match | Upgrade within episode | Match notification |
| match → nudge | Downgrade within episode | Match-ended notification |
| match → none | Episode ends | Match-ended notification if a partner actively changed their mood (`NOTIF-6`); none on expiry or reset (`LIFE-19`); `match_declined` on decline (`MATCH-12`) |
| nudge → none | Episode ends | None |
| nudge → nudge | A partner became undecided | Nudge notification to that partner, if not sent in this episode (`NOTIF-4`) |
| x → x (otherwise) | No change | None |

## 4. Responding to a match

A match notification lets each partner accept or decline. Accepting on both sides turns the match into a confirmed
date; one decline is enough to call it off.

- **MATCH-9** The `match` notification MUST carry two actions: *Accept* and *Decline* (UI terms in `I18N-11`).
  Action identifiers MUST contain the config entry ID and the partner ID. The same responses MUST be possible via
  `button.frisky_<p>_accept_match` / `button.frisky_<p>_decline_match` and the service `frisky.respond_to_match` (`ENT-7`, `SRV-1` apply).
- **MATCH-10** Each partner has a response per match episode: `none` (default), `accepted` or `declined`.
  A response is final for the episode and MUST NOT be changed. Responses MUST be persisted per partner.
- **MATCH-11** When **both** partners have `accepted`, the response result becomes `accepted`: both receive
  `match_accepted`, `binary_sensor.frisky_match_accepted` turns `on`, the event `frisky_match_accepted` is fired
  (data: `entry_id` only), and match protection is applied from this moment (`LIFE-18`).
- **MATCH-12** As soon as **one** partner `declined` – regardless of whether the other accepted, declined or has not
  responded – the response result becomes `declined`: the other partner receives `match_declined` (`NOTIF-20`), and the declining partner's mood
  MUST be cleared, which ends the match. No `match_ended` is sent. A second decline sends nothing further.
- **MATCH-13** If a partner does not respond, nothing happens. The match continues until it ends by expiry, reset,
  `clear_after_match` or a mood change.
- **MATCH-14** A response given when no match is active (e.g. tapping an old notification) MUST be ignored without
  any notification and without changing state.
- **MATCH-15** `match_accepted` and `match_declined` MUST NOT reveal which partner responded first or how.
  With two partners, the accepting partner can infer a decline; this is accepted (see `PRIV-9`).
- **MATCH-16** A single acceptance MUST NOT be visible to the other partner (no entity state, no notification).

Response result transitions within a match episode:

| Responses (A / B) | Result | Notification |
|-------------------|--------|--------------|
| none / none | – | – |
| accepted / none | – | `accept_pending` to A only |
| accepted / accepted | `accepted` | `match_accepted` |
| declined / any | `declined` | `match_declined` to the other partner only (once) |

## 5. Worked example

Partner A = `maybe`, partner B = `yes_please` with default rules → rule `(maybe, yes_please, nudge)` → outcome `nudge`.
This result is fixed. If the user adds a custom mood `cuddle` with `matches_with: [maybe]`, then `cuddle` + `maybe` yields `match`,
while `cuddle` + `yes_please` yields `none` until a rule is added.

## 6. Open questions

- **Q-MATCH-1** Should outcomes beyond `nudge`/`match` be possible later (e.g. `cuddle` as a separate outcome type with its own notification)? Current model allows adding types without breaking the evaluation order.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
