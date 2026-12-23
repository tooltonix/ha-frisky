# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.5] – 2026-12-23

### Added

- After picking a mood, a ring shows how long you can still think again, with *Cancel* and *Apply now*. The card keeps counting when
  you close the dialog (LIFE-22 to LIFE-24, CARD-13).
- *Push when … chooses*: an optional message when the other one has picked a mood and you have not. Only if you have both turned it
  on; never for a mood that always means no, and never says which one (NOTIF-25, NOTIF-26, ADR-0015).

### Changed

- A mood that is visible to everyone now shows up for others after the waiting time, not at once, so that it can be cancelled
  unnoticed (LIFE-22).

## [0.1.4] – 2026-12-22

### Changed

- The match shows one circle with a check mark again instead of two initials: grey, half filled once one of you has accepted,
  full once you both have (CARD-4).
- The other one's mood opens from a person symbol at the top right of your own mood again, instead of a row of its own (CARD-10).
- What *Visible to everyone* means is explained behind its info button only, no longer below the switch (CARD-5).
- Beginning and end of a match stand in one line (CARD-4).
- Settings: every entry of the menu opens one page with everything on it. No more second menus for *Moods*, *Quiet hours* and
  *Notifications*. The moods are tabs, with a plus for a new one; deleting a mood is a switch (CFG-17 to CFG-20).

### Documentation

- README: four screenshots taken in Home Assistant itself, and a short guide for a mood with its own picture.

## [0.1.3] – 2026-12-22

### Added

- A mood can have a picture of its own, for example an SVG from `config/www`; the card shows it instead of the emoji (MOOD-10).

## [0.1.2] – 2026-12-22

### Added

- *Take back* an acceptance while the other one has not answered (MATCH-19).
- The card says how long a match lasts and when it extended your mood (LIFE-18, LIFE-20).
- A question before you end a match by ending or changing your mood (CARD-12).
- A summary at the end of the setup, where both people can still be corrected (CFG-16).
- Deleting a mood is a step of its own and asks first (CFG-18).

### Changed

- Only the two of you can act, not even an administrator (SRV-1, ADR-0014). Automations still can.
- The setup no longer preselects a user or phone by chance, does not offer what is taken, and leaves out watches and
  `notify.notify` (CFG-10, CFG-15).
- A running mood keeps its end when you change it without picking a duration (LIFE-21).
- *since* on the card is always the start of the match (MATCH-20).
- Clearer card: two circles with initials for your answers, *Waiting for* with the name, *Mood: name* as a row of its own instead of
  the small person, *End mood* instead of *Clear mood*, *Visible to everyone* instead of *Show my mood* with the explanation right
  below, statistics as rows, easier to tell buttons (CARD-3, CARD-4, CARD-5, CARD-9, CARD-10).
- Notifications in the options are two pages, and the texts use `{matches}` instead of plural code. Your own texts keep working
  (CFG-19, NOTIF-24).

### Fixed

- Entities gave away whether and when somebody had set a mood or answered, although it was hidden (PRIV-5, PRIV-13).
  Automations that use the state `not_set` of a hidden mood need a change: it is *unknown* now.

## [0.1.1] – 2026-12-22

### Added

- *Cuddle* 🤗 as a fourth default mood. It only matches *Cuddle* (MATCH-17).
- The other partner's mood on the card, behind a small person at the top right, while both show theirs (CARD-10).
- Who accepted a match and when, on the card (MATCH-16, CARD-4).
- A help text behind every question mark in the options, instead of a link to this repository (CFG-14).
- *Match with* on the page of every mood that can match (CFG-9).

### Changed

- It is a match or it is not: *Maybe*, nudges and *I'm in* are gone. The update removes them and keeps your own moods.
  Automations that use the state `nudge` or `nudge_total` need a change (ADR-0013).
- Picking another mood during a match starts over: if it still fits, both answer again (MATCH-18).
- A match keeps both moods for 30 minutes instead of 2 hours, and 4 hours is no longer offered as a duration. Values you
  changed yourself stay (CFG-13).
- Clearer card: the result in its own area with a circle for the answers, the time left runs clockwise and evenly, dialogs
  open at the top with an X (CARD-3, CARD-4, CARD-11).
- Shorter, friendlier notification texts.

### Removed

- The options for nudge notifications and for counting nudges (NOTIF-17, NOTIF-18, NOTIF-23, STAT-7).

## [0.1.0] – 2026-12-22

### Added

- Private mood matching for two partners: four neutral default moods, own moods with their own rules, and three
  results – no match, nudge 😏 and match 🔥 (MOOD-*, MATCH-*).
- Moods expire after 15 minutes by default; other durations, *Extend*, a daily reset and quiet hours are available
  (LIFE-*).
- Discreet push notifications with *Accept* / *Decline*, *I'm in* and *Extend* (NOTIF-*).
- A dashboard card that shows each partner only their own mood, the result and the settings (CARD-*).
- Entities with fixed English IDs, services and events for automations; no switches or lights that voice assistants
  could pick up (ENT-*, SRV-*).
- Optional match statistics with the consent of both partners, retention and deletion (STAT-*).
- Setup and all options in the user interface, in eight languages (CFG-*, I18N-*).
- Only the two partners can change anything; moods stay hidden unless their owner shares them (PRIV-*).
- Supports Home Assistant 2025.4 and newer (ADR-0008).

[Unreleased]: https://github.com/tooltonix/ha-frisky/compare/v0.1.5...HEAD
[0.1.5]: https://github.com/tooltonix/ha-frisky/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/tooltonix/ha-frisky/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/tooltonix/ha-frisky/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/tooltonix/ha-frisky/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/tooltonix/ha-frisky/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/tooltonix/ha-frisky/releases/tag/v0.1.0
