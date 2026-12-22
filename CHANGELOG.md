# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://github.com/tooltonix/ha-frisky/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/tooltonix/ha-frisky/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/tooltonix/ha-frisky/releases/tag/v0.1.0
