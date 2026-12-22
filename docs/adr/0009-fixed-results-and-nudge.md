# ADR-0009: Fixed results for the built-in moods, "almost" becomes "nudge"

- Status: Points 1 and 2 superseded by [ADR-0013](0013-match-or-no-match.md) (supersedes the naming in ADR-0007, refines ADR-0004)
- Date: 2026-12-22

## Context

In the first days of real use the integration was hard to understand. Three things stood out:

- *Almost* / "Fast-Match" sounds as if a match had nearly happened. What it does is give one person a gentle push.
- Every pair of moods could be configured, although nobody wanted different results for the four built-in moods.
- *Maybe* + *Maybe* gave no result at all, although two undecided people are exactly the case for a gentle push.

The share threshold ("show mood only from") and the 4-hour default duration were not understood or not wanted either.

## Decision

1. The soft outcome is called `nudge` (UI: "Nudge 😏" / "Anstupser 😏") in texts, entity states, events, service
   responses, options and storage.
2. Results between the four built-in moods are fixed (MATCH-17). *Maybe* + *Maybe* is a nudge to both.
   Rules can only be edited for pairs that include a custom mood.
3. The share threshold is removed. A partner who shows their mood shows every mood.
4. A mood lasts 15 minutes by default. A duration chosen for a running mood applies at once and only to that mood.

## Consequences

- Most couples never need the rule fields; for built-in moods they are hidden unless custom moods exist.
- The statistics field is called `nudge_total`.
- With a short default, *Extend* counted from now would add nothing shortly before the end. It now adds to the
  current expiry (LIFE-12), and *I'm in* never shortens a mood (NOTIF-18).

## Alternatives considered

- Keep `almost` internally and rename only the texts – two names for one thing, confusing in automations.
- Remove the soft outcome – it is the only thing that helps an undecided person decide.
- Remove rules completely – custom moods would never match anything.
