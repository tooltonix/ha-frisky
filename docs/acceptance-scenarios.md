# Acceptance scenarios

> Status: **Draft** · Each scenario becomes at least one automated test. Scenario IDs are stable.

Unless stated otherwise: default moods and rules ([02](specification/02-moods.md)), `default_duration` = 4 h (longer than the
product default of 15 minutes, so time-shifted moods overlap),
`debounce_seconds` = 60, `expiry_reminder_minutes` = 30, no quiet hours, sharing off.
Partners are **A** and **B**. Times are local.

## Matching and notifications

### SC-01 Time-shifted match
- **Given** A sets `yes_please` at 18:00
- **When** B sets `surprise_me` at 20:30
- **Then** after debounce (20:31) the outcome is `match`
- **And** both partners receive one `match` notification
- Covers: MATCH-7, LIFE-9, NOTIF-4

### SC-02 Mood expired before partner reacted
- **Given** A sets `yes_please` at 17:00 (expires 21:00)
- **When** B sets `surprise_me` at 21:30
- **Then** the outcome stays `none` and no notification is sent
- **And** A received an `expiry_reminder` at 20:30
- Covers: LIFE-5, LIFE-10

### SC-03 Extend from reminder
- **Given** A set `yes_please` at 17:00 and received the reminder at 20:30
- **When** A taps *Extend* at 20:35
- **Then** A's mood expires at 01:00 (four hours added to 21:00)
- **And** B setting `surprise_me` at 21:30 results in `match`
- Covers: LIFE-12, NOTIF-8

### SC-04 Blocking mood overrides
- **Given** A has `yes_please`
- **When** B sets `not_tonight`
- **Then** the outcome is `none` and nobody is notified
- Covers: MATCH-6

### SC-05 Nudge, then upgrade
- **Given** A has `maybe`, B has `yes_please` → outcome `nudge`; only A (undecided) receives `nudge`, B receives nothing
- **When** A changes to `yes_please`
- **Then** outcome is `match` and both receive a `match` notification (no second `nudge`)
- Covers: NOTIF-4, NOTIF-5, NOTIF-17

### SC-06 Match ends
- **Given** outcome `match` was notified
- **When** B changes to `not_tonight`
- **Then** both receive `match_ended`
- **And** the message does not reveal who changed or to what
- Covers: NOTIF-6, NOTIF-7

### SC-07 Nudge ends silently
- **Given** outcome `nudge` was notified
- **When** A clears their mood
- **Then** outcome is `none`, no notification is sent, and A's `nudge` notification is removed from A's device
- Covers: NOTIF-21

### SC-08 Rapid changes are debounced
- **Given** A has `yes_please`
- **When** B sets `surprise_me`, then `not_tonight`, then `yes_please` within 40 seconds
- **Then** exactly one evaluation happens, 60 s after the last change, resulting in `match`
- **And** no `match_ended` is sent
- Covers: LIFE-9

### SC-09 Clear after match
- **Given** `clear_after_match_minutes` = 60 and a notified `match` at 21:00
- **When** it is 22:00
- **Then** both moods are cleared, outcome is `none`, and no `match_ended` is sent
- Covers: LIFE-8, NOTIF-6

### SC-13 Clear-after-match is cancelled when the match ends early
- **Given** `clear_after_match_minutes` = 60 and a notified `match` at 21:00
- **When** B changes to `not_tonight` at 21:20
- **Then** both receive `match_ended`, and at 22:00 nothing is cleared (A keeps their mood)
- Covers: LIFE-8

## Responses and match duration

### SC-50 Both accept
- **Given** a match notified at 20:01
- **When** A taps *Accept* at 20:05 and B taps *Accept* at 20:12
- **Then** at 20:05 only A receives `accept_pending` (B receives nothing); at 20:12 both receive `match_accepted`, `binary_sensor.frisky_match_accepted` is `on`
  and `frisky_match_accepted` is fired
- **And** both moods are extended to at least 22:12
- Covers: MATCH-11, MATCH-16, LIFE-18, NOTIF-19

### SC-51 One declines after the other accepted
- **Given** a match; A has accepted
- **When** B taps *Decline*
- **Then** only A receives `match_declined` (not `match_ended`); B's notification is removed; B's mood is cleared and the outcome is `none`
- **And** the text does not say who declined
- Covers: MATCH-12, MATCH-15, NOTIF-20, NOTIF-21

### SC-52 Both decline
- **Given** a match
- **When** A declines, then B declines
- **Then** at A's decline, B receives `match_declined` and A's notification is removed; the match ends
- **And** B's later decline is ignored (`MATCH-14`) and sends nothing
- Covers: MATCH-12, MATCH-14, NOTIF-20

### SC-53 No response
- **Given** a match and no responses
- **When** the moods expire
- **Then** the match ends without any notification, and the `match` notification is removed from both devices
- Covers: MATCH-13, LIFE-19, NOTIF-21

### SC-54 Late tap
- **Given** a match ended at 22:00
- **When** A taps *Accept* on the old notification at 22:30
- **Then** nothing happens
- Covers: MATCH-14

### SC-58 I'm in
- **Given** A has `yes_please` since 18:00, B sets `maybe` at 20:30
- **Then** only B receives `nudge` with the action *I'm in*
- **When** B taps *I'm in* at 20:45
- **Then** B's mood becomes `yes_please` (lowest order that matches A's mood) with B's default duration, the outcome is
  evaluated immediately, and both receive `match` with *Accept* / *Decline*
- Covers: NOTIF-17, NOTIF-18

### SC-59 Nudge notifications disabled
- **Given** `nudge_notifications` is off
- **When** A has `yes_please` and B sets `maybe`
- **Then** `sensor.frisky_result` is `nudge`, but nobody receives a notification
- Covers: NOTIF-17

### SC-55 Match protection with time-shifted moods
- **Given** A sets `yes_please` at 18:00 (expires 22:00), `match_hold` = 2 h
- **When** B sets `yes_please` at 20:00 and the match starts at 20:01
- **Then** A's mood now expires at 22:01; B's mood keeps 00:00
- **And** at 22:01 the match ends without notification
- Covers: LIFE-18, LIFE-19

### SC-56 Per-partner default duration
- **Given** A's `default_duration` is 4 h and B's is 6 h
- **When** both set a mood via the select entity at 19:00
- **Then** A's mood expires at 23:00 and B's at 01:00
- Covers: LIFE-2, ENT-4

### SC-57 Responses in statistics
- **Given** both consented to statistics; in November 6 matches, 4 accepted, 1 declined
- **When** `frisky.get_statistics` is called for November
- **Then** `matches_total` is 6, `accepted_total` 4, `declined_total` 1, `acceptance_rate` ≈ 0.67, and entries contain no partner identity
- Covers: STAT-5, STAT-6, STAT-11

## Quiet hours

### SC-10 Notification held during work hours
- **Given** B has quiet hours Mon–Fri 08:00–17:00
- **And** on Monday A sets `yes_please` at 12:00, B sets `surprise_me` at 12:10
- **Then** A receives `match` at 12:11, B receives nothing
- **When** it is 17:00 and the outcome is still `match`
- **Then** B receives `match`
- Covers: LIFE-14, LIFE-15, LIFE-17

### SC-11 Held notification becomes invalid
- **Given** the situation of SC-10
- **When** A's mood expires at 16:00
- **Then** B receives nothing at 17:00 (and no `match_ended`, since B never got `match`)
- Covers: LIFE-15, NOTIF-6

### SC-12 Night
- **Given** B has quiet hours daily 23:00–07:00, A sets `yes_please` at 01:00 while B has `maybe`
- **Then** A (keen) receives nothing; B's `nudge` (B is undecided) is held
- **And** at 07:00 B receives `nudge` only if A's mood is still active (default duration → expired at 05:00 → nothing)

## Privacy

### SC-20 Default: nothing visible
- **Given** default settings, A has `not_tonight`
- **Then** `select.frisky_a_mood` and `sensor.frisky_a_mood_expires` are unknown, and `hidden` is not among the options
- Covers: PRIV-1

### SC-21 Reciprocal sharing
- **Given** `reciprocal_sharing` on, A shares, B does not
- **Then** both mood selects are unknown
- **When** B enables sharing
- **Then** both selects show the real labels

### SC-22 Share threshold **(withdrawn)**

With sharing on, every mood is shown, including *Not tonight*.

### SC-23 Partner cannot set the other's mood
- **Given** the service call `frisky.set_mood` for partner B is made in the context of A's HA user
- **Then** it fails with a validation error and nothing changes
- Covers: SRV-1

### SC-25 Partner cannot change the other's entities
- **Given** partner A is logged in to Home Assistant
- **When** A selects `on` on `select.frisky_b_show_mood` or selects an option on `select.frisky_b_mood`
- **Then** the action fails with a validation error and B's state is unchanged
- Covers: ENT-7

### SC-60 Other household members cannot change anything
- **Given** a household of four: the two partners A and B, and two further HA users without admin rights (e.g. children)
- **When** such a user calls `set_mood`, `clear_mood`, `extend_mood` or `respond_to_match` for A, selects an option on
  A's mood or duration select, selects `on` on A's `show_mood` or `count_matches` select, presses A's response button, or
  triggers A's notification action from their own device
- **Then** each attempt fails with a validation error (the notification action is ignored) and nothing changes
- **And** a non-partner admin and an automation without user context may still act for A; a partner who is an admin
  may still change only their own data; a partner of another couple is treated like any other user
- Covers: SRV-1, ENT-7, NOTIF-18, CFG-1

### SC-26 Entities are hidden by default
- **When** Frisky is set up
- **Then** all Frisky entities are registered as hidden and do not appear on the auto-generated dashboard
- Covers: ENT-8

### SC-27 Self confirmation
- **Given** A has enabled `self_confirmation` and does not share
- **When** A sets `yes_please` at 19:00
- **Then** only A receives "Your mood is set until 23:00." without the mood name
- Covers: NOTIF-15, NOTIF-16

### SC-24 Logs are clean
- **When** any scenario runs with debug logging
- **Then** no log line contains a mood name or mood ID
- Covers: PRIV-3

## Statistics

### SC-40 No recording without both consents
- **Given** A has statistics consent on, B off
- **When** a match happens
- **Then** nothing is added to the match log
- Covers: STAT-1, STAT-2

### SC-41 Match is logged without moods
- **Given** both partners consented
- **When** a match starts at 21:00 and ends at 22:10 because B changes to `not_tonight`
- **Then** the log contains one entry `{started_at: 21:00, ended_at: 22:10, end_reason: changed}`
- **And** the entry contains no mood, mood ID or partner identity
- Covers: STAT-5, STAT-6

### SC-42 Evaluation via service
- **Given** 6 logged matches in November, 4 of them on a Friday
- **When** A calls `frisky.get_statistics` for November
- **Then** the response contains `matches_total: 6` and `by_weekday.friday: 4`
- **And** the same call by a non-partner HA user is rejected
- Covers: STAT-11, STAT-12

### SC-43 One partner deletes everything
- **Given** a log with entries and both consents on
- **When** B calls `frisky.clear_statistics`
- **Then** the log is empty immediately, without A's confirmation
- Covers: STAT-9

### SC-44 Consent withdrawn
- **Given** both consented and a match is ongoing
- **When** A turns consent off
- **Then** recording stops; the ongoing entry is closed with the current time and no further entries are added
- Covers: STAT-3

### SC-45 Monthly summary
- **Given** `statistics_summary` = monthly, 6 matches in November
- **When** it is 1 December, 10:00
- **Then** both receive "This month: 6 matches 🔥" (subject to quiet hours)
- **And** for a month without matches no summary is sent
- Covers: STAT-14, STAT-15, STAT-16

### SC-46 Retention
- **Given** `statistics_retention_days` = 30
- **When** the daily cleanup runs
- **Then** entries older than 30 days are deleted
- Covers: STAT-8

## Persistence and configuration

### SC-30 Restart
- **Given** A has `yes_please` until 23:00 and outcome is `nudge` (notified)
- **When** Home Assistant restarts at 21:00
- **Then** A's mood, expiry, outcome and episode flags are restored and no duplicate `nudge` is sent

### SC-31 Expired during downtime
- **Given** outcome `match` was notified and A's mood expires at 22:00
- **When** Home Assistant is down from 21:30 to 22:30
- **Then** on startup A's mood is unset, outcome is `none`, and no notification is sent
- Covers: LIFE-6, LIFE-19

### SC-32 Symmetric rules
- **Given** a custom mood `cuddle` with a `nudge` rule to `maybe`
- **When** the user adds `maybe` to `cuddle.matches_with`
- **Then** `cuddle` appears in `maybe.matches_with`
- **And** the former `nudge` rule between them is removed
- Covers: MATCH-2, MATCH-3

### SC-33 Deleting an active mood
- **Given** A has active mood `surprise_me`
- **When** the user deletes `surprise_me`
- **Then** A is unset, rules referencing it are removed, outcome is re-evaluated, and no notification is sent for A's change
- Covers: MOOD-6

## Entity IDs and voice assistants

### SC-61 Fixed entity IDs in any language
- **Given** Home Assistant runs in German and the device is renamed to *Zuhause* in the setup dialog
- **When** the couple *Alex* and *Sam* is set up
- **Then** every entity ID starts with `frisky_` and uses the English keys, e.g.
  `select.frisky_alex_mood` and `sensor.frisky_result`
- Covers: ENT-9

### SC-62 *(withdrawn)*

### SC-63 No switches for voice bridges
- **Given** a configured couple
- **Then** Frisky has no `switch`, `light`, `fan`, `input_boolean` or `media_player` entity
- **And** *Show my mood* and *Count our matches* are selects with the options `off` and `on`
- Covers: ENT-10

### SC-64 *(withdrawn)*

### SC-65 Setup tells the user to keep name and area
- **When** the config flow finishes
- **Then** the success message asks to keep the suggested name and leave the area empty
- Covers: CFG-7

## Simple by default

### SC-66 Both undecided
- **Given** A and B both set `maybe`
- **Then** after debounce the outcome is `nudge` and both receive `nudge` with *I'm in*
- **When** A taps *I'm in*
- **Then** A's mood becomes `yes_please`, the outcome stays `nudge`, and nobody receives anything new
- **When** B taps *I'm in* as well
- **Then** the outcome is `match` immediately and both receive `match`
- Covers: MATCH-17, NOTIF-4, NOTIF-17, NOTIF-18

### SC-67 Change the duration of a running mood
- **Given** the default duration is 15 minutes and A sets `maybe` at 19:00
- **When** A selects `2 h` at 19:10
- **Then** A's mood expires at 21:10 and the duration select shows `2 h`
- **When** A sets `yes_please` at 19:20
- **Then** it expires at 19:35 and the duration select shows `15 min` again
- **And** the select also returns to `15 min` when a mood ends
- Covers: LIFE-2, LIFE-3

### SC-68 Results between built-in moods are fixed
- **Given** the options contain a `match` rule between `maybe` and `yes_please`
- **Then** the outcome of the two is `nudge`
- **And** editing a built-in mood offers only custom moods as rule partners, or no rule fields if there are none
- Covers: MATCH-17

### SC-69 *(withdrawn)*

### SC-70 Every page is saved on its own
- **Given** the options dialog is open
- **When** the user changes the quiet hours of A and selects *Save*
- **Then** the change is stored and in use, and the menu is shown again
- **When** the user opens another page and leaves it with the back button
- **Then** nothing changes, and the page above is shown
- Covers: CFG-8, CFG-12

### SC-71 Rules only when they apply
- **When** the user adds a custom mood that is not blocking
- **Then** a second step asks what it fits with, without offering `not_tonight`
- **When** the user turns on *Always means no* for it
- **Then** no rules are asked, and its existing rules are removed
- Covers: CFG-9, MOOD-5

### SC-72 Phones by name
- **Given** a phone named "Blue phone" is signed in as the Home Assistant user "Sam"
- **When** the setup asks for a phone
- **Then** the list starts with "Blue phone (Sam)" and does not contain `persistent_notification` or `send_message`
- Covers: CFG-10

### SC-73 Seeing one's own mood
- **Given** A does not share
- **When** A sets `not_tonight`
- **Then** A's own view shows `not_tonight` with its expiry, and `select.frisky_<a>_mood` stays *unknown*
- Covers: SRV-4, PRIV-1

### SC-74 No hint about the other partner
- **Given** B has the own view open and no mood set
- **When** A sets, extends, changes and clears a mood
- **Then** B gets no message, and B's view is the same as before
- Covers: PRIV-10, PRIV-11

### SC-75 A nudge is only for the undecided partner
- **Given** A set `yes_please` and B set `maybe`
- **Then** B's view shows `nudge` with *I'm in*, A's view shows `none` and A gets no message
- **When** A changes to `not_tonight`
- **Then** B's view changes only after the debounce
- Covers: PRIV-11, PRIV-12

### SC-76 A single acceptance in the own view
- **Given** a match
- **When** A accepts
- **Then** A's view shows `accepted`, B gets no message
- **When** B accepts as well
- **Then** both views show that the match is accepted
- Covers: MATCH-16, SRV-4

### SC-77 Nobody else gets the own view
- **When** a child or an administrator who is not a partner sends the command
- **Then** it is rejected with `not_a_partner`, and no data follows
- **And** a partner cannot ask for the other partner's view
- Covers: SRV-5

### SC-78 Statistics in the own view
- **Given** only A counts matches
- **Then** `statistics` is `null` for both
- **When** B counts matches as well and a match follows
- **Then** both views count one match, without times
- Covers: STAT-19

### SC-79 Reload with the own view open
- **Given** A has the own view open
- **When** the integration is reloaded
- **Then** A gets `null` and then the full view again, without subscribing anew
- **And** after the entry is removed, A gets `null`
- Covers: SRV-6

### SC-80 The card is there without setup
- **Given** the integration is set up
- **When** a partner opens any dashboard
- **Then** the browser has loaded the card, without a resource added by hand
- Covers: CARD-1

### SC-81 Acting on the own view only
- **When** A sets a mood, taps *I'm in*, answers a match or changes a setting through the card's commands
- **Then** only A's data changes, and no service call with a mood is fired
- **And** the same commands from a child or an administrator who is not a partner are rejected with `not_a_partner`
- Covers: SRV-7, SRV-8

### SC-82 Nothing is sent before *Done*
- **Given** A opens the dialog and picks a mood and a duration
- **Then** nothing has been sent
- **When** A taps *Cancel*
- **Then** the mood is unchanged
- **When** A opens it again
- **Then** the current mood and the default duration are preselected
- Covers: CARD-3

### SC-83 Result, buttons and settings on the card
- **Given** a nudge for A
- **Then** the card shows it with its time and *I'm in*
- **Given** a match
- **Then** it shows *Accept* and *Decline*
- **When** A taps the bars at the top right
- **Then** the statistics open, or an explanation while not both count matches
- **When** Home Assistant refuses a change of a setting
- **Then** the reason appears and the setting goes back
- Covers: CARD-4, CARD-5, CARD-8

### SC-84 The card is invisible for others
- **When** a child opens the dashboard with the card
- **Then** the card is not shown and takes up no space
- Covers: CARD-2

### SC-85 The card survives a restart
- **Given** the card is open
- **When** Home Assistant restarts and the integration is not ready yet
- **Then** the card tries again and shows the current state without reloading the page
- Covers: CARD-8

### SC-86 Tapping a notification opens the page with the card
- **Given** the page `/dashboard-us/mood` is set in the options
- **When** a notification is sent
- **Then** tapping it opens that page on Android and iOS
- **And** an address of another server is refused in the options
- Covers: NOTIF-22

### SC-87 A new phone or name
- **Given** the integration is set up
- **When** the couple picks another phone or name for A under *Names and phones* and saves
- **Then** A's notifications go to the new phone, and all entity IDs stay the same
- **And** the same phone for both partners is refused
- Covers: CFG-11, ENT-9
