# 03 – Matching

> Status: **Draft**

## 1. Rule model

Two moods either match or they do not. There is nothing in between (ADR-0013). The rule set is a symmetric relation
`R ⊆ M × M`.

- **MATCH-1** The rule set MUST be derivable from the `matches_with` lists of all moods.
- **MATCH-2** Rules MUST be symmetric. When the user adds `y` to `x.matches_with`, the integration MUST add `x` to
  `y.matches_with`. Removing works the same way.
- **MATCH-3** *(withdrawn)*
- **MATCH-4** Every mood that is not blocking MUST match itself.
- **MATCH-17** *Fixed moods.* Whether a built-in mood (`not_tonight`, `yes_please`, `surprise_me`, `just_cuddle`, also after
  renaming) always means no is fixed: only `not_tonight` does. `just_cuddle` MUST match nothing but itself, whatever is
  stored or listed elsewhere. What the other moods match with is the couple's choice (`CFG-9`).

## 2. Outcome evaluation

Input: the active mood of partner A (`a`, or `unset`) and of partner B (`b`, or `unset`).

```text
evaluate(a, b):
    if a is unset or b is unset:          return none
    if a.blocks_all or b.blocks_all:      return none
    if a == b or (a, b) in R:             return match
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
| none → match | New match episode | Match notification |
| match → none | Episode ends | Match-ended notification if a partner actively changed their mood (`NOTIF-6`); none on expiry or reset (`LIFE-19`); `match_declined` on decline (`MATCH-12`) |
| x → x (otherwise) | No change | None |

## 4. Responding to a match

A match notification lets each partner accept or decline. Accepting on both sides turns the match into a confirmed
date; one decline is enough to call it off.

- **MATCH-9** The `match` notification MUST carry two actions: *Accept* and *Decline* (UI terms in `I18N-11`).
  Action identifiers MUST contain the config entry ID and the partner ID. The same responses MUST be possible via
  `button.frisky_<p>_accept_match` / `button.frisky_<p>_decline_match` and the service `frisky.respond_to_match` (`ENT-7`, `SRV-1` apply).
- **MATCH-10** Each partner has a response per match episode: `none` (default), `accepted` or `declined`.
  A response is final for the episode, except that an acceptance can be taken back (`MATCH-19`). Responses MUST be
  persisted per partner.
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
- **MATCH-16** A single acceptance is shown to the other partner only in their own view (`SRV-4`), so they know that it is
  their turn. It MUST NOT appear in an entity state and MUST NOT send them a notification.
- **MATCH-18** *New mood, new match.* When a partner picks **another** mood during a match, or clears theirs, their own
  view MUST show no match at once, and their answers to the old match MUST be ignored. The other partner's view does not
  change before the evaluation (`LIFE-9`, `PRIV-11`); a mood both show changes for the other one after the waiting time (`LIFE-22`). If the moods still match then, a **new** match begins: both
  receive `match` again and answer anew. Going back to the mood the match began with, or changing only the duration,
  keeps the match. The other partner can infer that somebody chose again, but not what; this is accepted.
- **MATCH-19** *Taking an acceptance back.* As long as the other partner has not answered, a partner MAY take their
  acceptance back in their own view (`can_withdraw`). Their response is `none` again, the match goes on, and they can answer
  anew. The other partner MUST NOT be notified; their own view only stops showing the acceptance (`MATCH-16`). The own
  `accept_pending` notification MUST be removed. Once both accepted, nothing can be taken back.
- **MATCH-20** `outcome_since` MUST be the start of the match in both own views, whatever happens during it.

Response result transitions within a match episode:

| Responses (A / B) | Result | Notification |
|-------------------|--------|--------------|
| none / none | – | – |
| accepted / none | – | `accept_pending` to A only |
| accepted / none, A takes it back | – | none; `accept_pending` is removed |
| accepted / accepted | `accepted` | `match_accepted` |
| declined / any | `declined` | `match_declined` to the other partner only (once) |

## 5. Worked example

Partner A = `yes_please`, partner B = `surprise_me` with default rules → outcome `match`. If the user adds a custom mood
`movie_night` that matches only `yes_please`, then `movie_night` + `yes_please` yields `match`, `movie_night` +
`movie_night` as well, and `movie_night` + `surprise_me` yields `none`.

## 6. Open questions

- **Q-MATCH-1** *(resolved by ADR-0013)* Outcomes beyond `match`.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
