# 01 – Glossary

| Term | Definition |
|------|------------|
| **Couple** | One Frisky configuration entry. Consists of exactly two partners. |
| **Partner** | A person in the couple. Linked to a Home Assistant user and a notification target. Referred to as *partner A* and *partner B* in this spec; the order has no meaning. |
| **Mood** | A user-defined state a partner can set, e.g. "Not tonight" or "Yes please". Identified by a stable `mood_id`. |
| **Mood order** | Integer position of a mood in the configured list. Used for display and to tell which partner of a nudge pair is undecided (`NOTIF-17`). |
| **Blocking mood** | A mood flagged `blocks_all`. While either partner has a blocking mood, the outcome is always `none`. |
| **Active mood** | A mood that is set and not expired. A partner without an active mood is *unset*. |
| **Rule** | A relationship between two moods: `match` or `nudge`. Rules are symmetric. |
| **Outcome** | Result of evaluating both partners' active moods: `none`, `nudge` or `match`. |
| **Built-in mood** | One of the four default moods, recognised by its `mood_id` even after renaming. Results between built-in moods are fixed (`MATCH-17`). |
| **Nudge** | A soft outcome: at least one partner is undecided, nobody says no. Shown to users as "Nudge" / "Anstupser". |
| **Match** | A full outcome: both partners want the same thing. |
| **Undecided partner** | In a nudge pair, the partner whose mood has the lower order; with the same mood, both. Receives the nudge notification (`NOTIF-17`). |
| **Response** | A partner's answer to a match: *accept* or *decline*. Final per episode. |
| **Accepted match** | Both partners accepted the match (a confirmed date). UI: "Match accepted". |
| **Match protection** | Automatic extension of both moods for `match_hold` after a match starts or is accepted. |
| **Episode** | The period from the moment an outcome becomes `nudge` or `match` until it returns to `none`. Notifications are deduplicated per episode. |
| **Expiry** | The point in time after which an active mood becomes unset. |
| **Quiet hours** | Per-partner time window during which notifications to that partner are held. |
| **Held notification** | A notification postponed by quiet hours, delivered at the end of the window if still valid. |
| **Debounce** | Waiting period after a mood change before the outcome is evaluated. |
| **Sharing** | A partner's opt-in to reveal their mood to the other partner via entities. |
| **Reciprocity** | Optional rule: a partner sees the other's mood only if they share their own. |
| **Match log** | Optional, consent-based record of match episodes (start, end, end reason) used for statistics. |
| **Masked state** | The state *unknown* shown by an entity instead of the real mood (internally `hidden`). |
