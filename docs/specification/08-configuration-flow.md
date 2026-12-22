# 08 – Configuration flow

> Status: **Draft**

## 1. Config flow (initial setup)

| Step | Fields | Validation |
|------|--------|------------|
| `partner_a` | Display name, HA user | Name not empty; user chosen. |
| `partner_a_phone` | Phone | Chosen (`CFG-15`). |
| `partner_b`, `partner_b_phone` | The same | MUST differ from partner A in name, user and phone. |
| `summary` | Menu: set up, or change one of the two | Shows names, users and phones (`CFG-16`). |

On finish: default mood set (`MOOD-9`), default settings and default notification texts (`NOTIF-12`) are written to `options`.

- **CFG-1** One couple per Home Assistant instance: the manifest sets `single_config_entry: true`, so the integration
  page offers no *Add service* button and a second setup is aborted (`single_instance_allowed`). Code MUST still keep
  entries apart by `entry_id` (services, tags, storage); a partner of another entry is treated like any other user
  (`SRV-1`, SC-60).
- **CFG-2** No YAML configuration. `CONFIG_SCHEMA = cv.config_entry_only_config_schema`.

## 2. Options flow

Implemented as a menu that is shown again after every step (`CFG-8`):

| Menu entry | Content |
|------------|---------|
| **Moods** | List; add, edit (name, emoji, picture, *Always means no*, *Match with*), reorder, delete (`CFG-9`, `CFG-17`, `CFG-18`). |
| **Timing** | per partner `default_duration`, `match_hold`, duration presets, `daily_reset_time`, `clear_after_match_minutes`, `expiry_reminder_minutes`, `debounce_seconds`. |
| **Privacy** | `reciprocal_sharing`. |
| **Quiet hours** | Pick a partner, then up to three windows (start, end, weekdays). |
| **Notifications** | Two pages (`CFG-19`): per partner `self_confirmation` and `dashboard_path` (`NOTIF-22`); the message per notification type. |
| **Statistics** | `statistics_retention_days`, `statistics_summary` (off/weekly/monthly), summary time, *Delete statistics now*. Consent itself is per partner via the *Count our matches* select (`STAT-2`). |
| **Names and phones** | Change display name and notify service (`CFG-11`). Changing the HA user is not allowed (re-create the entry). |

- **CFG-3** Every options change MUST reload the evaluation engine without restarting Home Assistant and MUST trigger re-evaluation (`MATCH-7`).
- **CFG-4** Validation errors MUST be shown inline with translated messages.
- **CFG-5** The options menu MUST show the everyday settings first – *Moods*, *Quiet hours*, *Notifications*,
  *Statistics* – and group everything else under **Advanced** (`debounce_seconds`, duration presets, `daily_reset_time`,
  `clear_after_match_minutes`, `expiry_reminder_minutes`, `reciprocal_sharing`, retention).
  Defaults MUST work without ever opening *Advanced*.
- **CFG-6** Every option MUST have a short description in plain words (`data_description` in the translation files),
  using the terms of `I18N-11`, with an example where a number, time or rule is asked for. Repeated fields (quiet
  windows 2 and 3) are described once, at the first window.
- **CFG-7** After setup, Home Assistant shows its *name and area* dialog for the new device. The success message of the
  config flow (`config.create_entry.default`) MUST tell the user in one or two short sentences to keep the suggested name and to leave
  the area empty (an area makes the device show up in area views and voice assistants), and to reload the page once, so that the
  card appears in the card picker. Entity IDs do not depend on the
  name (`ENT-9`).
- **CFG-8** Every page MUST have a *Save* button that stores its changes right away and returns to the menu. There is no
  second step to save, and closing the dialog MUST NOT lose anything that was saved. The menu MUST say so.
- **CFG-9** One page MUST show everything about a mood: name, emoji, picture, *Always means no* and *Match with*. *Match with*
  offers all other moods that can match and starts with **everything selected** for a new mood, so a yes matches every
  yes until the couple changes it. *Always means no* is only offered for custom moods. `not_tonight` and `just_cuddle`
  have no list and are never offered in one (`MATCH-17`). While a mood always means no, its list MUST be ignored.
- **CFG-10** The setup MUST list phones by their device name and the name of the Home Assistant user they belong to,
  before any other notify service. Services that cannot reach one person privately (`persistent_notification`, visible
  to the whole household; `notify`, all devices) or need a target entity (`send_message`), and watches, MUST NOT be offered. Services
  that do not belong to a device with the app MUST be marked as not recognised as a phone.

- **CFG-11** *Names and phones* MUST let the couple change display name and phone of both partners after setup, with the
  rules of the setup (different names and phones, list as in `CFG-10`). The Home Assistant user stays fixed. Entity IDs MUST NOT
  change with the name (`ENT-9`).

- **CFG-12** On every page below the overview, the dialog MUST show a back button instead of the close button. It leads one
  level up without saving. If the dialog of a Home Assistant version is built differently, the close button stays
  (ADR-0012).
- **CFG-13** An update MUST replace stored defaults of an older version by the new ones, and MUST keep everything the
  couple changed itself. A stored value equal to the old default counts as unchanged. Moods and settings that no longer
  exist MUST disappear without a message, and new default moods MUST be added at the end if there is room for them.
- **CFG-14** The question mark in the dialogs of the setup and of the options MUST show a help text for the current page, in
  plain words with an example, and MUST NOT open a website. Before the first setup the script for it is not loaded yet;
  only then does Home Assistant's own link remain.
- **CFG-15** *Nobody is picked by chance.* The setup MUST suggest a user only if one is left, and a phone only if exactly one
  belongs to that user. Otherwise the field stays empty and MUST be filled. Users and phones that are taken, and phones of other
  users, MUST NOT be offered. When the user changes, the phone chosen before MUST be dropped.
- **CFG-16** Before anything is created, a summary MUST show both people. Each can be corrected from there without entering the rest
  again.
- **CFG-17** The list of moods MUST offer *Add a new mood* and *Back to the menu* in words. Picking a mood leads to a page
  with *Edit*, *Delete* and the way back.
- **CFG-18** Deleting a mood MUST be a step of its own that names the mood and asks for confirmation.
- **CFG-19** *Notifications* MUST lead to two pages: one for the switches and the page to open, one for the texts.

## 3. Default settings

| Setting | Default |
|---------|---------|
| `default_duration` (per partner) | 15 min |
| `match_hold` | 30 min |
| `daily_reset_time` | disabled |
| `clear_after_match_minutes` | 0 (disabled) |
| `expiry_reminder_minutes` | 30 |
| `debounce_seconds` | 60 |
| `reciprocal_sharing` | on |
| `share` (per partner) | off |
| Quiet hours | none |
| `self_confirmation` (per partner) | off |
| Statistics consent (per partner) | off |
| `statistics_retention_days` | 365 |
| `statistics_summary` | off |
| `duration_presets` | 15, 30, 60, 120 minutes, plus *until reset time* if a daily reset is set |
| `language` | Home Assistant language at setup (seed texts, plural rules) |
| Summary time | 10:00 |
| `dashboard_path` | empty (Home Assistant opens as usual) |

## 4. Open questions

- **Q-CFG-1** Home Assistant options flows are limited for editing lists. Evaluate subentries (config subentries) for moods vs. a menu-based approach during implementation.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
