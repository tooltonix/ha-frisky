# ADR-0013: Match or no match, nothing in between

- Status: Accepted (supersedes points 1 and 2 of ADR-0009)
- Date: 2026-12-22

## Context

v0.1.0 had a soft outcome: with *Maybe*, the undecided partner got a nudge and could tap *I'm in*. Playing through every
combination with two phones showed that nobody understood it. *Maybe* is half a yes, *I'm in* felt like accepting but was
not, *Maybe* + *Maybe* needed two rounds, and the mood changed by itself on the way. Every explanation needed another one.

The result also hid what decides about it: which moods match was fixed or on a second page.

## Decision

1. The mood *Maybe*, the outcome `nudge`, its notification, the action *I'm in* and the options for them are removed.
2. A mood is a yes or, with *Always means no*, a no. *Match with* on the page of a mood lists what it matches with, with
   everything selected at first.
3. A fourth default mood, *Cuddle*, matches only itself. It covers "not that, but close to you" without a soft outcome.
4. After a match, both still answer with *Accept* or *Decline*. The other partner's yes is visible on the card (MATCH-16).

## Consequences

- An update removes *Maybe* and the settings for nudges without asking (CFG-13), keeps custom moods and adds *Cuddle*.
- `sensor.frisky_result` no longer takes the state `nudge`, `get_statistics` has no `nudge_total`, and automations that
  use them need a change.
- Stored states and statistics of v0.1.0 can still be read; what is left of nudges is dropped.

## Alternatives considered

- Better words for the nudge – several were tried on the phone, none was understood.
- *Maybe* as an ordinary yes – then it says the same as *Yes please*.
- *Maybe* only for custom rules – the couple would have to build what we could not explain.
