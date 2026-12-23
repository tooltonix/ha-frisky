<p align="center">
  <img src="custom_components/frisky/brand/icon.png" width="128" height="128" alt="Frisky icon">
</p>

# Frisky for Home Assistant

> Private mood matching for couples. Set your mood, get notified when it's mutual.

[![Status: alpha](https://img.shields.io/badge/status-alpha-orange.svg)](docs/implementation-status.md)
[![Tests](https://github.com/tooltonix/ha-frisky/actions/workflows/tests.yml/badge.svg)](https://github.com/tooltonix/ha-frisky/actions/workflows/tests.yml)
[![HACS: custom](https://img.shields.io/badge/HACS-custom-orange.svg)](https://hacs.xyz/)

> [!NOTE]
> Frisky is an **alpha** (v0.1). Every change runs through automated tests, but it is still new in daily life, and details
> may change between versions. Six of the eight languages still need a review by native speakers.
> See [implementation status](docs/implementation-status.md) for what is done and what is still missing.

## What it does

Each partner privately sets a mood – for example *Not tonight*, *Yes please*, *Surprise me* or *Cuddle*.
When both moods are compatible, both partners receive a discreet push notification. If they are not, nobody finds out.

- **Private by default** – the other partner never sees your mood unless you choose to share it.
- **Your own moods** – names, emojis and which moods match are fully configurable in the UI.
- **A match or nothing** – when it fits, both get a push 🔥 with *Accept* / *Decline*. Both accept → "Match confirmed".
- **Time to think again** – a ring shows when your choice starts to count. Until then you can cancel it unnoticed, or apply it at once.
- **A nudge to choose** – optional and only if you both want it: a push when the other one has picked a mood and you have not.
  It never says which one, and a no stays private.
- **Time-aware** – moods expire, can be extended, and notifications respect quiet hours.
- **Local only** – no cloud, no external service; notifications use the Home Assistant Companion App.
- **Optional statistics** – if you both agree: when and how often you matched, with retention and one-tap deletion.
- **Automation-friendly** – a `frisky_outcome_changed` event lets you dim the lights on a match.

## How it works

| You both want to | One of you does not, or has not said anything |
|:---:|:---:|
| 🔥 **Match** – both get a push with *Accept* / *Decline*; both accept → "Match confirmed" | Nothing happens – and nobody finds out why |

More in [How Frisky works – in plain words](docs/concept.md).

## Installation

Home Assistant **2026.11 and newer** has HACS built in as **Marketplace**; older releases use HACS.

1. Add the repository `https://github.com/tooltonix/ha-frisky`:
   - **Marketplace:** *Add from link* → paste the address under *GitHub link*, type *Integration* → *Add*. Home Assistant
     asks you to connect GitHub first if you have not done so.
   - **HACS:** ⋮ → *Custom repositories* → paste the address, type *Integration*.
2. Open **Frisky** there, install it and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Frisky*, then pick both partners: their
   Home Assistant user and the phone that should receive notifications. Phones are listed with their device name and
   user, e.g. *Blue phone (Sam)*. Pick a phone, not a watch.
4. Home Assistant then asks for a name and an area for the new device. **Keep the name and leave the area
   empty** – an area shows the device in area views and to voice assistants.
5. Add the [dashboard card](#dashboard-card). That is all you need for daily use.

## Dashboard card

| A match | Both have accepted |
|:---:|:---:|
| <img src="docs/images/card.png" width="300" alt="Card with the own mood, the time left, a match with Accept and Decline, three settings and the statistics button"> | <img src="docs/images/card-confirmed.png" width="300" alt="The same card after both have accepted: the circle around the check mark is full"> |
| **Tap your mood to change it** | **A mood of your own with a picture** |
| <img src="docs/images/card-dialog.png" width="300" alt="Dialog with four moods as large buttons and the duration"> | <img src="docs/images/card-picture.png" width="300" alt="Dialog with a fifth mood, Movie night, that shows a popcorn picture instead of an emoji"> |
| **Time to think again** | **The card keeps counting** |
| <img src="docs/images/card-pending.png" width="300" alt="Dialog with a large ring that runs out, an X in the middle, the text Active in 43 seconds, and the buttons Cancel and Apply now"> | <img src="docs/images/card-counting.png" width="300" alt="The card while the choice can still be cancelled: ring and text show the seconds left"> |

1. Open the dashboard → ✏️ *Edit* → *Add card* → search for **Frisky**. In YAML:
   `type: custom:frisky-card`. If the card is not listed right after the installation, reload the page (in the
   app: close and reopen it).
2. Optional: *Settings → Devices & services → Frisky → ⚙️ → Notifications → Page to open*, e.g.
   `/dashboard-us/mood`. Tapping a notification then opens the page with your card.
3. Optional: a picture instead of an emoji. Put the file into `config/www`, then *Settings → Devices & services → Frisky → ⚙️ →
   Moods* → *Picture* of the mood, e.g. `/local/movie.svg`. Anyone who knows the address can open the picture
   without logging in.

One card is enough for both of you: each partner sees only their own mood. If **both** of you switch on *Visible to everyone*, the person
symbol at the top right of your mood opens the other one's mood. For children, guests and everybody else the
card is invisible. *Push when … chooses* also works only once you have **both** switched it on. The ⓘ next to the title explains every part.

The entities described below are only needed for automations or if you want to build your own dashboard.

## Requirements

Home Assistant **2025.4 or newer** on any installation type and hardware (Home Assistant OS,
Container, Core, Raspberry Pi, x86 …) and the Home Assistant Companion App (Android or iOS) on both phones.
The integration is pure Python without extra dependencies and runs on the Python that ships with Home Assistant.

| Home Assistant | Python it ships with | Tested |
|----------------|----------------------|:------:|
| 2025.4 (oldest supported) | 3.13 | ✅ |
| 2026.2 | 3.13 | ✅ |
| 2026.10 | 3.14 | ✅ |
| 2026.12 (current) | 3.14 | ✅ |

You do not need to install or choose Python yourself – Home Assistant brings it. Details and the date of the last
check: [Implementation status – Compatibility](docs/implementation-status.md#compatibility).

## Families and other people at home

Only the two partners can change anything in Frisky. Children, guests and everybody else, administrators
included, are refused with *"Only the two of you can do this."* – on dashboards, in the app and through
the API. Moods stay *Unknown* for everybody unless a partner shares theirs.

| | Partner (own data) | Partner (other's data) | Administrator, not a partner | Children and other users | Automations |
|---|:---:|:---:|:---:|:---:|:---:|
| Set or end a mood, sharing, duration, answer a match | ✅ | ❌ | ❌ | ❌ | ✅ |
| Set up Frisky and choose the partners | only administrators | | ✅ | ❌ | – |

Give children and guests an account **without** administrator rights. A family example and step-by-step setup:
[Families and other people in your home](docs/household.md).

## Privacy notes

- Home Assistant has no per-user entity permissions. Frisky therefore shows *Unknown* instead of a mood unless sharing is enabled.
- The dashboard card takes care of this by itself. If you put the *entities* on a dashboard, show them only to the two of
  you with a `conditional` card and a `user` condition:

```yaml
type: conditional
conditions:
  - condition: user
    users:
      - <user_id_partner_a>
      - <user_id_partner_b>
card:
  type: entities
  entities:
    - select.frisky_alex_mood
    - select.frisky_sam_mood
    - sensor.frisky_result
```

- Frisky entities are hidden by default, so they never show up on the auto-generated dashboard. Add them only to a dashboard of your choice.
- **Add this to your `configuration.yaml` and restart Home Assistant.** Without it, Home Assistant keeps a record in
  its database of *when* you had a match and – because it stores every action you take with entities or notification
  buttons – even **which mood you picked** and **who tapped *Decline***. The history page would show the timing to everybody in your household; the
  database (and your backups) would hold the rest. Frisky cannot switch this off by itself.

```yaml
recorder:
  exclude:
    entity_globs:
      - select.frisky_*
      - sensor.frisky_*
      - binary_sensor.frisky_*
      - switch.frisky_*
      - button.frisky_*
    event_types:
      - frisky_outcome_changed
      - frisky_match_accepted
      - call_service                    # holds the mood you pick on the dashboard
      - mobile_app_notification_action  # holds who tapped Accept / Decline

logbook:
  exclude:
    entity_globs:
      - select.frisky_*
      - sensor.frisky_*
      - binary_sensor.frisky_*
      - switch.frisky_*
      - button.frisky_*
```

- Side effect: Home Assistant then no longer stores any action or notification button press in its database. Nothing in
  the normal user interface uses them. Entries from before stay until Home Assistant deletes old data by itself
  (after 10 days by default).
- Notifications have no title by default, so the name never shows on your lock screen.
- Home Assistant administrators can read Frisky's storage files, which are part of your backups, and could write an
  automation that acts for one of you.

Details: [Privacy and storage](docs/specification/07-privacy-and-storage.md).

## Voice assistants

Frisky has no switches or lights, and all its entities are hidden. Most voice assistants therefore never
see them. Check the ones that can expose them anyway:

| How you connect a voice assistant | Frisky visible? | What to do |
|---|:---:|---|
| Assist, or Alexa / Google via Home Assistant Cloud | no | Nothing. Do not expose them under *Settings → Voice assistants*. |
| Google Assistant via YAML | no | Nothing, unless you list them under `entity_config`. |
| Alexa via your own skill (YAML) without `filter` | no | Nothing. |
| Alexa via your own skill (YAML) **with** `filter` | if the filter includes `select` | Add `exclude_entity_globs: [select.frisky_*]`. |
| HomeKit Bridge | no | Nothing, unless you include them one by one. |
| Emulated Hue | no | Nothing – it only exposes on/off domains, and Frisky has none (`ENT-10`). |
| Your own scripts or blueprints that expose whole domains | maybe | Leave out `*.frisky_*`. |

Entity IDs always start with `frisky_` and use English keys, whatever your Home Assistant language or the
device name (`ENT-9`). Patterns such as `select.frisky_*` therefore always match.


## Documentation

- [Families and other people in your home](docs/household.md)
- [Specification](docs/specification/00-overview.md)
- [Acceptance scenarios](docs/acceptance-scenarios.md)
- [Architecture](docs/architecture.md)
- [Decision records](docs/adr/)
- [Roadmap](docs/roadmap.md)

## Development

You need:

- [uv](https://docs.astral.sh/uv/) – it installs the right Python (3.14.2 or newer for development) by itself.
- Docker – only for the end-to-end test and the version matrix. The end-to-end test needs port 8123 to be free.

```bash
uv sync --group dev
uv run pytest                 # unit + integration tests
uv run ruff check . && uv run ruff format --check . && uv run mypy custom_components
CHROME=/usr/bin/google-chrome node --test tests/card/*.test.mjs   # dashboard card (Node.js 22 or newer)
./scripts/e2e.sh              # end-to-end test against a real Home Assistant container
./scripts/matrix.sh           # the CI version matrix (Home Assistant 2025.4 … latest), one container per row
```

Good to know:

- Code must run on the **oldest** supported Python (3.13), even though development uses 3.14; mypy checks against 3.13.
- The version matrix runs in containers because the older Home Assistant releases need packages that are compiled
  during installation. To run a row without Docker, you need a C compiler and must name the Python version
  explicitly, e.g. `uv venv --python 3.13` – otherwise uv picks the newest Python it finds.
- `scripts/matrix.sh` and `.github/workflows/tests.yml` contain the same rows; change both together.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). AI coding agents: read [AGENTS.md](AGENTS.md) first.

## Disclaimer

Frisky is an independent community project. It is not affiliated with
or endorsed by Home Assistant or the Open Home Foundation.

## License

[MIT](LICENSE)
