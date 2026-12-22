# ADR-0014: Only the two partners act, and nothing shows that a mood is set

- Status: Accepted
- Date: 2026-12-22

## Context

v0.1.1 let an administrator who is not a partner act for either partner, for example on the device page. It also showed
*Not set* while no mood was set and *unknown* while a hidden one was, so everybody in the household could see when somebody
picked a mood (PRIV-5 accepted that). A check found three more hints: the duration select changed with a hidden mood, the response
buttons showed when they were pressed, and unchanged states were reported again with a new time stamp.

## Decision

1. Only the partner themself and calls without a user (automations, scripts) may change a partner's data. Administrators are
   rejected like everybody else (SRV-1).
2. While a mood is not shown, mood, expiry and duration are *unknown*, with and without a mood (PRIV-5).
3. Entities write a state only when it changed, and buttons never show when they were pressed (PRIV-13).

## Consequences

- An administrator can no longer repair a mood in the user interface. Reloading, the options and automations still work.
- Automations stay a way around the rule, because Home Assistant does not tell who wrote them. Blocking them would break
  useful ones such as ending both moods at night.
- Automations that react to `not_set` of a hidden mood need a change.
- The text *Unknown* comes from Home Assistant and cannot be replaced by a friendlier one.

## Alternatives considered

- A state such as *Private* – possible for the select only as an option, which could then be picked, and not for the others.
- An option for the old behaviour – one more setting that weakens privacy without a use.
