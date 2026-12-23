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

### SC-05 *(withdrawn)*

### SC-06 Match ends
- **Given** outcome `match` was notified
- **When** B changes to `not_tonight`
- **Then** both receive `match_ended`
- **And** the message does not reveal who changed or to what
- Covers: NOTIF-6, NOTIF-7

### SC-07 *(withdrawn)*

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

### SC-58 *(withdrawn)*

### SC-59 *(withdrawn)*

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
- **Given** B has quiet hours daily 23:00–07:00, A sets `yes_please` at 01:00 while B has `yes_please`
- **Then** A receives `match`; B's `match` is held
- **And** at 07:00 B receives `match` only if it still lasts (both moods have expired → nothing)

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
- **Given** a household of four: the two partners A and B, and further HA users: children without admin rights and an
  administrator who is not a partner
- **When** such a user calls `set_mood`, `clear_mood`, `extend_mood` or `respond_to_match` for A, selects an option on
  A's mood or duration select, selects `on` on A's `show_mood` or `count_matches` select, presses A's response button, or
  triggers A's notification action from their own device
- **Then** each attempt fails with a validation error (the notification action is ignored) and nothing changes
- **And** an automation without user context may still act for A; a partner who is an admin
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
- **Given** A has `yes_please` until 23:00 and outcome is `match` (notified)
- **When** Home Assistant restarts at 21:00
- **Then** A's mood, expiry, outcome and episode flags are restored and no duplicate `match` is sent

### SC-31 Expired during downtime
- **Given** outcome `match` was notified and A's mood expires at 22:00
- **When** Home Assistant is down from 21:30 to 22:30
- **Then** on startup A's mood is unset, outcome is `none`, and no notification is sent
- Covers: LIFE-6, LIFE-19

### SC-32 Symmetric matches
- **Given** a custom mood `movie_night` that matches nothing else
- **When** the user adds `yes_please` to what `movie_night` matches with
- **Then** `movie_night` also appears in the list of `yes_please`
- **When** the user removes it there
- **Then** it is gone on both sides
- Covers: MATCH-2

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
- **And** *Visible to everyone* and *Count our matches* are selects with the options `off` and `on`
- Covers: ENT-10

### SC-64 *(withdrawn)*

### SC-65 Setup tells the user to keep name and area
- **When** the config flow finishes
- **Then** the success message asks to keep the suggested name and leave the area empty
- Covers: CFG-7

## Simple by default

### SC-66 *(withdrawn)*

### SC-67 Change the duration of a running mood
- **Given** the default duration is 15 minutes and A sets `surprise_me` at 19:00
- **When** A selects `2 h` at 19:10
- **Then** A's mood expires at 21:10 and the duration select shows `2 h`
- **When** A sets `yes_please` at 19:20
- **Then** it expires at 19:35 and the duration select shows `15 min` again
- **And** the select also returns to `15 min` when a mood ends
- Covers: LIFE-2, LIFE-3

### SC-68 *(withdrawn)*

### SC-69 *(withdrawn)*

### SC-70 Every page is saved on its own
- **Given** the options dialog is open
- **When** the user changes the quiet hours of A and selects *Save*
- **Then** the change is stored and in use, and the menu is shown again
- **When** the user opens another page and leaves it with the back button
- **Then** nothing changes, and the page above is shown
- Covers: CFG-8, CFG-12

### SC-71 Always a no
- **When** the user adds a custom mood
- **Then** the same page asks what it matches with; everything is selected, and `not_tonight` and `just_cuddle` are not offered
- **When** the user turns on *Always means no* for it
- **Then** its matches are removed on both sides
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

### SC-75 No match gives nothing away
- **Given** A set `yes_please`
- **When** B has no mood, or `not_tonight`, or `just_cuddle`
- **Then** A's view is exactly the same in all three cases, and nobody gets a message
- Covers: PRIV-10, PRIV-11

### SC-76 A single acceptance in the own view
- **Given** a match
- **When** A accepts
- **Then** A's view shows `accepted`; B's view shows that the partner accepted and still offers *Accept* / *Decline*
- **And** no entity changes and B gets no notification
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
- **When** A sets a mood, answers a match or changes a setting through the card's commands
- **Then** only A's data changes, and no service call with a mood is fired
- **And** the same commands from a child or an administrator who is not a partner are rejected with `not_a_partner`
- Covers: SRV-7, SRV-8

### SC-82 Nothing is sent before *Done*
- **Given** A opens the dialog and picks a mood and a duration
- **Then** nothing has been sent
- **When** A closes the dialog with the X
- **Then** the mood is unchanged
- **When** A has no mood and opens it again
- **Then** the default duration is preselected
- Covers: CARD-3

### SC-83 Result, buttons and settings on the card
- **Given** no match
- **Then** the card shows *No match yet* and no buttons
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

### SC-88 The partner's mood on the card
- **Given** only A shows their mood
- **Then** neither card offers the other partner's mood
- **When** B shows theirs as well
- **Then** a button on each card opens the other partner's mood with the time it ends
- **When** one of them stops showing it
- **Then** the button is gone, and an open dialog closes
- Covers: CARD-10, PRIV-10

### SC-89 Help on every page
- **When** the user taps the question mark on a page of the options
- **Then** a text explains this page with an example, and no website opens
- **And** the text exists in all languages
- Covers: CFG-14

### SC-90 Cuddle only matches cuddle
- **Given** A set `just_cuddle`
- **Then** there is a match only if B set `just_cuddle` as well, whatever the options contain
- Covers: MATCH-17

### SC-91 Nobody can tell when something happened
- **Given** A does not show their mood
- **When** A sets, changes or ends a mood or its duration, or presses *Accept*
- **Then** no entity changes its state, its attributes or its time stamps, except the result itself
- Covers: PRIV-13

### SC-92 A running mood keeps its end
- **Given** A's mood runs until 21:00
- **When** A opens the dialog
- **Then** it says that the mood runs until 21:00, and no duration is preselected
- **When** A picks another mood without a duration and taps *Done*
- **Then** the new mood ends at 21:00 as well
- **When** A changes nothing and taps *Done*
- **Then** nothing is sent
- Covers: LIFE-21, CARD-3

### SC-93 Ending the mood ends the match
- **Given** a match
- **When** A ends the mood or picks another one
- **Then** the card asks first: *This also ends your match.*
- **Given** no match
- **Then** nothing is asked
- Covers: CARD-12

### SC-94 Taking a yes back
- **Given** a match that only A accepted
- **When** A taps *Take back*
- **Then** the match goes on, A can answer again, and B's card no longer shows A's yes
- **And** B gets no notification
- **When** both have accepted
- **Then** nothing can be taken back
- Covers: MATCH-19

### SC-95 How long a match lasts
- **Given** A's mood runs until 20:00 and B's until 22:00
- **When** they match at 19:02
- **Then** both cards say that the match lasts until 20:00
- **Given** A's mood would end at 19:15
- **When** they match at 19:01
- **Then** A's mood runs until 19:31, and A's card says that the match extended it
- Covers: LIFE-18, LIFE-20

### SC-96 Texts without code
- **When** the couple opens the message texts
- **Then** no text contains plural code, only `{time}`, `{matches}` or `{count}`
- **When** they save a text with an unknown placeholder or a stray brace
- **Then** the error appears at this field and the other inputs stay
- **And** a text with plural forms written in 0.1.1 still works
- Covers: NOTIF-24

### SC-97 What the statistics count
- **Given** both count their matches
- **When** a match is accepted by both, declined, runs out, or ends because a mood was ended
- **Then** it counts as one match, and as accepted only if both had accepted
- Covers: STAT-19

### SC-98 The setup picks nobody by chance
- **Given** several users and phones
- **Then** no user is preselected, and a phone only if it is the only one of the chosen user
- **And** watches and phones of other users are not offered
- **When** the user is changed in the summary
- **Then** the phone chosen before is gone, and the other person keeps everything
- Covers: CFG-10, CFG-15, CFG-16

### SC-99 No mood looks like a hidden mood
- **Given** A does not show their mood
- **Then** mood, expiry and duration are *unknown*, with and without a mood
- Covers: PRIV-5

### SC-100 A mood runs out
- **Given** A's mood ends before B's, without a match, with an open match, or with a confirmed one
- **When** it ends
- **Then** the match is over on both cards, and B's mood keeps running
- **And** nobody gets a message about it; the match notification disappears
- Covers: LIFE-5, LIFE-19, LIFE-20

### SC-101 The other one declines
- **Given** A accepted a match
- **When** B declines
- **Then** A gets "Not tonight after all 💤" without a name, and B only sees the notification disappear
- Covers: MATCH-12, MATCH-15, NOTIF-20

### SC-102 Cancel or apply a choice
- **Given** A and B have a match and A picks another mood
- **When** A cancels within the waiting time
- **Then** mood, match and answers are as before, and B was not told anything
- **When** A picks a mood and applies it at once
- **Then** the moods are compared at once, or once B's own waiting time is over
- Covers: LIFE-22, LIFE-23, LIFE-24, CARD-13

### SC-103 The other one has chosen
- **Given** both turned on the push for a choice, and B has no mood
- **When** A picks a mood and the waiting time is over
- **Then** B gets "Your turn: pick your mood 😊" once, without a name or a mood
- **And** B gets nothing if A cancels, picks a mood that always means no, or only one of them turned it on
- **And** B gets nothing about it if B already has a mood
- Covers: NOTIF-25, NOTIF-26, LIFE-15
