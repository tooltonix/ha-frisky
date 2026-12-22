# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://github.com/tooltonix/ha-frisky/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/tooltonix/ha-frisky/releases/tag/v0.1.0
