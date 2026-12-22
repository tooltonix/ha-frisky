# 02 – Moods

> Status: **Draft**

## 1. Mood model

Each mood has the following attributes:

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `mood_id` | string (slug, `^[a-z0-9_]{1,32}$`) | yes | Stable identifier. Generated from the name on creation, never changed afterwards. |
| `name` | string (1–40 chars) | yes | Display name chosen by the user. |
| `emoji` | string (0–8 chars) | no | Optional emoji or symbol shown before the name. |
| `image` | string | no | Optional picture for the card, a path below `/local/` (`MOOD-10`). |
| `order` | integer ≥ 0 | yes | Display position. Unique within the couple. |
| `blocks_all` | boolean | yes | If `true`, the mood is blocking (see [03 – Matching](03-matching.md)). |
| `matches_with` | list of `mood_id` | yes (may be empty) | Moods this mood matches. Every mood that is not blocking matches itself (`MATCH-4`). |

Display label: `"{emoji} {name}"` if an emoji is set, otherwise `"{name}"`.

## 2. Requirements

- **MOOD-1** The integration MUST allow creating, renaming, reordering and deleting moods through the options flow.
- **MOOD-2** The number of moods MUST be between 2 and 12.
- **MOOD-3** `mood_id` MUST be unique within a couple and MUST NOT change when the mood is renamed.
- **MOOD-4** At most one mood SHOULD be flagged `blocks_all`. More than one MAY be allowed; the behaviour is identical.
- **MOOD-5** A blocking mood MUST NOT have entries in `matches_with`. The options flow MUST NOT ask for rules of a blocking mood and MUST remove existing ones when a mood becomes blocking (`CFG-9`).
- **MOOD-6** When a mood is deleted, all references to it in other moods' rules MUST be removed, and any partner whose active mood is the deleted mood MUST become unset (silently, without notification).
- **MOOD-7** Rules MUST be stored and displayed symmetrically (see `MATCH-2`).
- **MOOD-8** Mood names and emojis are user content and MUST NOT be translated by the integration.
- **MOOD-9** The default mood set (below) MUST be created on initial setup, using names in the Home Assistant language at setup time (English fallback). After setup the names are ordinary user content.
- **MOOD-10** A mood MAY have a picture. The card MUST show it instead of the emoji and MUST fall back to the emoji if it does
  not load. Only a picture file below `/local/` MUST be accepted, never another address. Everything that can only show text
  (entities, lists, notifications) keeps the emoji.

## 3. Default mood set

Neutral, family-safe defaults suitable for public distribution. They are **examples**: users are expected
to rename, add or remove moods to fit their relationship.

| order | `mood_id` | Default name (en) | Emoji | `blocks_all` |
|------:|-----------|-------------------|:-----:|:------------:|
| 0 | `not_tonight` | Not tonight | 🧊 | yes |
| 1 | `yes_please` | Yes please | 🔥 | no |
| 2 | `surprise_me` | Surprise me | 🎲 | no |
| 3 | `just_cuddle` | Cuddle | 🤗 | no |

Localized default names: see [09 – Localization](09-localization.md#3-default-texts).

Matches between the default (built-in) moods (symmetric):

|               | not_tonight | yes_please | surprise_me | just_cuddle |
|---------------|:-----------:|:----------:|:-----------:|:-----------:|
| **not_tonight** | – | – | – | – |
| **yes_please**  | – | match | match | – |
| **surprise_me** | – | match | match | – |
| **just_cuddle** | – | – | – | match |

`–` means no match. The couple can change what *Yes please* and *Surprise me* match with; `not_tonight` and
`just_cuddle` are fixed (`MATCH-17`).

## 4. Open questions

- **Q-MOOD-1** Should a mood carry an optional description shown in the options flow?
- **Q-MOOD-2** Should `surprise_me` get special behaviour later (e.g. randomizer, see roadmap), or stay an ordinary mood?

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
