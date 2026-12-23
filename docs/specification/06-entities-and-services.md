# 06 – Entities and services

> Status: **Draft**

All entities belong to one device per couple, named after the config entry title (default: `Frisky`).
`<p>` stands for a partner slug derived from the partner's display name at setup (e.g. `alex`).
The entity IDs below are fixed (`ENT-9`): they do not depend on the Home Assistant language or on the device name.
Users can still rename them in Home Assistant afterwards.

## 1. Entities

| Entity | Platform | State | Notes |
|--------|----------|-------|-------|
| `select.frisky_<p>_mood` | select | Mood label, `not_set` or unknown | Control to set the partner's mood. Options = all mood labels + `not_set`. When masked, with or without a mood, the state is unknown (see [07](07-privacy-and-storage.md)). |
| `select.frisky_<p>_mood_duration` | select | Duration preset | How long the running mood, or the next one, lasts (`LIFE-3`). Masked (unknown) under the same rules as the mood. Only the owner may change it (`ENT-7`). |
| `sensor.frisky_<p>_mood_expires` | sensor (`timestamp`) | `expires_at` or unknown | Masked (unknown) under the same rules as the mood. |
| `select.frisky_<p>_show_mood` | select | `off`, `on` | Sharing opt-in of that partner. A select, not a switch (`ENT-10`). |
| `select.frisky_<p>_count_matches` | select | `off`, `on` | Statistics consent of that partner (`STAT-2`). A select, not a switch (`ENT-10`). |
| `sensor.frisky_result` | sensor (`enum`) | `none`, `match` | Never masked; it is the shared result. |
| `binary_sensor.frisky_match` | binary_sensor | on/off | `on` while outcome is `match`. Convenience for automations and conditional cards. |
| `binary_sensor.frisky_match_accepted` | binary_sensor | on/off | `on` while the current match is accepted by both (`MATCH-11`). |
| `button.frisky_<p>_accept_match` / `button.frisky_<p>_decline_match` | button | always unknown | Respond to the current match (`MATCH-9`). Never shows when it was pressed (`PRIV-13`). |

- **ENT-1** Entities MUST use `has_entity_name = True` and translation keys for names.
- **ENT-2** Mood entities MUST NOT expose the real mood in state **or** attributes when masked.
- **ENT-3** Selecting `not_set` MUST clear the partner's mood. While a mood is masked, the select
  MUST report no current option, which Home Assistant shows as *unknown*. `hidden` MUST NOT be a selectable option.
- **ENT-4** Selecting a mood via the select entity MUST use that partner's chosen duration preset (`LIFE-3`);
  without a choice, the partner's `default_duration`.
- **ENT-5** All entities MUST restore from the integration's own storage, not from `RestoreEntity`, so masked values never leak into the restore cache.
- **ENT-6** Entities MUST declare attributes that are privacy-relevant as unrecorded (`_unrecorded_attributes`).
- **ENT-7** The ownership rule of `SRV-1` MUST also apply to `select.frisky_<p>_mood`, `select.frisky_<p>_show_mood`, `select.frisky_<p>_count_matches` and the response buttons:
  a partner MUST NOT change the other partner's mood or sharing setting through these entities. Violations raise a
  translated `ServiceValidationError` and change nothing.
- **ENT-8** All Frisky entities MUST be registered hidden by default (`entity_registry_visible_default = False`), so they
  do not appear on auto-generated dashboards. Users add them deliberately to a dashboard of their choice (`DOC-1`).
- **ENT-9** Entity IDs MUST be `<platform>.frisky_<key>` or `<platform>.frisky_<p>_<key>` with the
  English keys of the table above, independent of the Home Assistant language and of the device name chosen at setup.
  Reason: the recorder and logbook exclusions (`PRIV-6`, `PRIV-7`) match `*.frisky_*`; any other ID would
  let moods into the database.
- **ENT-10** Frisky MUST NOT create `switch`, `light`, `fan`, `input_boolean` or `media_player` entities.
  Voice bridges such as Emulated Hue expose these domains by default and ignore `hidden_by` and `entity_category`,
  so a partner's settings would show up in Alexa or Google Home. On/off settings are `select` entities with the
  options `off` and `on`.

## 2. Services

All services require `config_entry_id` when more than one couple is configured.

### `frisky.set_mood`

| Field | Required | Description |
|-------|----------|-------------|
| `partner` | yes | Partner slug or HA user ID. |
| `mood` | yes | `mood_id`. |
| `duration` | no | Duration (`HH:MM`), 15 min – 24 h. Defaults to the partner's `default_duration`. Mutually exclusive with `until_reset`. |
| `until_reset` | no | `true` sets the expiry to the next `daily_reset_time` (`LIFE-7`). Rejected if no reset time is configured. |

### `frisky.clear_mood`

| Field | Required | Description |
|-------|----------|-------------|
| `partner` | yes | Partner slug or HA user ID. |

### `frisky.extend_mood`

| Field | Required | Description |
|-------|----------|-------------|
| `partner` | yes | Partner slug or HA user ID. |
| `duration` | no | Time added to the current expiry (`LIFE-12`). Defaults to the partner's `default_duration`. |

### `frisky.respond_to_match`

| Field | Required | Description |
|-------|----------|-------------|
| `partner` | yes | Partner slug or HA user ID. |
| `response` | yes | `accept` or `decline` (`MATCH-9` … `MATCH-14`). |

### `frisky.get_statistics` / `frisky.clear_statistics`

See [10 – Statistics](10-statistics.md) (`STAT-9`, `STAT-11`, `STAT-12`).

- **SRV-1** If a service call originates from a Home Assistant user who is one of the two partners,
  that user MUST only be allowed to change **their own** mood. Calls without a user context
  (automations, scripts) are allowed, because Home Assistant does not say who is behind them. Calls by any other user
  (administrators, children or guests in the household, or a partner of another couple, `CFG-1`) MUST be rejected with a
  translated `ServiceValidationError` and change nothing. The same rule applies to notification actions: the
  `mobile_app_notification_action` event is checked against the user in its context.
- **SRV-2** Invalid `mood` or `partner` values MUST raise `ServiceValidationError` with a translated message.
- **SRV-3** Services MUST NOT return the mood of the other partner.

## 3. Events

See `NOTIF-14` (`frisky_outcome_changed`).

## 4. Dashboard guidance (documentation requirement)

- **DOC-2** The README MUST state that Frisky is an independent community project and not affiliated with or
  endorsed by Home Assistant or the Open Home Foundation. Home Assistant logos and artwork MUST NOT be used.
- **DOC-3** The README MUST explain which voice assistants can see Frisky entities (Assist, Alexa and
  Google via Home Assistant Cloud, Alexa and Google via YAML, HomeKit, Emulated Hue) and how to keep them out where
  a filter or bridge exposes them anyway.

## 5. Own view (WebSocket)

Entities look the same to every viewer (`PRIV-2`). The own view is the way for a partner to see their own data, e.g. in
a dashboard card. Command: `frisky/subscribe_own`, without parameters.

- **SRV-4** The command MUST send the view of the signed-in partner at once and again after every change of it:

  | Key | Content |
  |-----|---------|
  | `partner`, `name` | Partner ID (for the services above) and display name of the viewer. |
  | `mood` | `mood_id`, `set_at`, `expires_at` and `extended` (`LIFE-18`) of the viewer's **own** mood, shared or not; `null` without a mood. |
  | `pending` | `since`, `until` and `now` (time of the server when sent) of the viewer's **own** waiting time (`LIFE-22`); `null` without one. |
  | `outcome`, `outcome_since` | `none` or `match`, and since when (`MATCH-20`); `null` for `none`. |
  | `match_until` | When the match ends (`LIFE-20`); `null` without a match. |
  | `can_respond`, `response` | Whether the viewer can still answer the match, and their **own** answer (`none`, `accepted`). |
  | `can_withdraw` | Whether the viewer can take their acceptance back (`MATCH-19`). |
  | `partner_accepted`, `partner_name` | Whether the other partner accepted (`MATCH-16`); their display name, always. |
  | `match_accepted` | Both accepted (`MATCH-11`). |
  | `partner_mood` | Name of the other partner and their `mood` (`name`, `emoji`, `image`, `set_at`, `expires_at`, or `null` without one), only while it is shared (`PRIV-10`); otherwise `null`. |
  | `show_mood`, `count_matches`, `choice_push` | The viewer's own settings. |
  | `show_mood_needs_both` | The couple's setting `reciprocal_sharing`. |
  | `statistics` | Counts, see `STAT-19`; `null` unless both partners count matches. |
  | `moods` | `mood_id`, `name`, `emoji`, `image` of all moods, in order. |
  | `durations`, `default_duration` | Presets and the viewer's default, in minutes (`LIFE-3`). |
  | `until_reset` | Next daily reset, or `null` if none is configured (`LIFE-7`). |

- **SRV-5** Whose view is sent MUST follow from the signed-in user only. Every user who is not a partner MUST be rejected
  with the error `not_a_partner` and get no data, administrators included.
- **SRV-6** A subscription MUST survive a reload of the integration. While the integration is not loaded, the view is `null`.

The dashboard card ([11](11-dashboard-card.md)) writes with these commands:

| Command | Fields | Effect |
|---------|--------|--------|
| `frisky/set_own_mood` | `mood` (`mood_id` or `null`), and at most one of `minutes` (15 – 1440) and `until_reset` | Like `set_mood`; without a duration a running mood keeps its end (`LIFE-21`); `null` like `clear_mood`. |
| `frisky/own_action` | `action`: `accept`, `decline` or `withdraw` | Like the button of a notification (`MATCH-9`); `withdraw` see `MATCH-19`. |
| `frisky/own_pending` | `action`: `apply` or `cancel` | Ends the own waiting time (`LIFE-23`) or takes the choice back (`LIFE-24`); nothing without one. |
| `frisky/set_own_settings` | `show_mood`, `count_matches`, `choice_push` (all optional) | The first two like the `select` entities; `choice_push` (`NOTIF-25`) exists on the card only. |

- **SRV-7** These commands MUST act for the signed-in partner only, without a parameter for a partner. Everybody else,
  administrators included, MUST be rejected with `not_a_partner`. While the integration is not loaded the error is
  `not_loaded`; invalid values are rejected as in `SRV-2`.
- **SRV-8** They MUST NOT cause a service call for their own data, because Home Assistant would record it with the mood
  in it (`PRIV-6`).

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
