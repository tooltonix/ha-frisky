# ADR-0015: A message when the other one has chosen

- Status: Accepted
- Date: 2026-12-23

## Context

Both partners have to pick a mood before anything can happen. Who picks first often waits in vain, because the other one
does not think of it. A message helps, but until now nothing told that the other partner did something (`PRIV-11`).

## Decision

The message exists, but only if **both** ask for it on their card (`NOTIF-25`). It is an invitation, not a report (`NOTIF-26`):

- Nothing is sent for a mood that always means no. A no therefore looks exactly like no mood.
- Nothing is sent to somebody who already has a mood. A message without a match would tell them that the two do not fit.
- It is sent after the waiting time, so a choice can be taken back unnoticed (`LIFE-22` to `LIFE-24`).
- It names neither the mood nor the person.

## Consequences

- Whoever gets the message knows that the other one did not pick a no. Both agree to that by turning it on; the info button says so.
- Who then picks a mood and gets no match knows that the two moods differ, but not how.
- The card does not tell whether the other partner turned it on. It says that both have to.
