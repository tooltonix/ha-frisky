# 11 – Dashboard card

> Status: **Draft**

One card for daily use: `custom:frisky-card`. It has no options. It shows the own view (`SRV-4`) of whoever is
signed in, so both partners can use the same dashboard.

- **CARD-1** The integration MUST serve the card and load it in the frontend by itself: no resource to add, no separate
  download, nothing from a CDN. After an update, browsers MUST get the new file (checksum in the address).
- **CARD-2** The card MUST take its data only from `subscribe_own`. For everybody who is not a partner it MUST be
  invisible and take up no space. While a dashboard is being edited it shows a short note instead, so that it can be
  found and moved.
- **CARD-3** The card shows the own mood, shared or not, with the time it ends as text, whether a match extended it (`LIFE-18`), and
  the time left as a ring, which runs out clockwise and evenly. Tapping it opens a dialog with the moods as large buttons, the
  duration, *Done* and, with a mood set, *End mood*. Without a mood, the viewer's default duration (`LIFE-2`) MUST be preselected.
  With one, the dialog MUST say until when it runs and preselect no duration; without a new choice the end stays (`LIFE-21`).
  Nothing MUST be sent before *Done* or *End mood*; closing with the X sends nothing. No swipe gestures.
- **CARD-4** The result stands in an area like the mood. It is either *No match yet*, with a question mark in a circle, or a
  match, with a check mark in a circle: grey while nobody has accepted, half filled once one of the two has, full once both have. Below a match:
  when it began (`MATCH-20`), how long it lasts (`LIFE-20`), both in one line, and, on a line of its own, *Waiting for* the partner by name, that the
  partner accepted, or that both did (`MATCH-16`). While the viewer can answer, *Accept*, clearly the main button, and *Decline* are
  below it (`can_respond`); after an acceptance a small *Take back* (`MATCH-19`). *No match yet* MUST NOT say why. An info
  button in the area explains the circle, the end and taking back.
- **CARD-5** *Visible to everyone*, *Count our matches* and *Push when (name) chooses* are below the result, set off by space, without a heading.
  Each has its own info button that explains only this setting. The one of *Visible to everyone* MUST say that every user of this
  Home Assistant sees the mood then, even without a match, and when both have to switch it on. The one of the push MUST say when none comes (`NOTIF-26`) and that both have to switch it on. Statistics (`STAT-19`) open
  in a dialog from a button with three bars at the top right. While not both partners count matches, the dialog says
  how to turn it on.
- **CARD-6** All texts MUST come from the translation files (section `common`, `I18N-2`). Exception: name and description
  in the card picker, for which Home Assistant offers no translation. The info button explains every part in plain words
  with an example. Times and durations follow the language, time format and time zone of the user's profile.
- **CARD-7** Names of moods are user content and MUST be inserted as text, never as HTML.
- **CARD-8** The card MUST recover by itself after a restart of Home Assistant or a lost connection. A rejected command
  MUST show the reason, and the card MUST go back to what is really set.
- **CARD-9** Everything MUST be usable at a width of 320 px without scrolling sideways, by keyboard, and in light and dark
  themes (theme variables only). Text on the main colour MUST be black or white, whichever reads better. A button that cannot be
  used yet MUST look clearly different.
- **CARD-10** While both show their mood (`PRIV-10`), a person symbol at the top right of the own mood, labelled
  *Mood: name*, opens the other partner's mood in a dialog: name, symbol, time left as a ring, and when it ends, or that none is set. Otherwise the
  symbol MUST NOT be there, and an open dialog MUST close. Nothing says who switched it off.
- **CARD-11** Dialogs open at the top of the screen, with the title on the left and an X on the right, except for `CARD-13`.
- **CARD-12** Ending the mood or picking another one while the card shows a match MUST first ask: *This also ends your match.* Without a
  match, nothing is asked.
- **CARD-13** While the own choice can still be taken back (`LIFE-22`), the card shows the waiting time instead of the time left: as a ring that
  runs out evenly, and as text, *Active in 42 seconds*. After *Done* a dialog with the name of the mood shows the same ring large, with an X in
  the middle, and *Cancel* and *Apply now*. The X in the ring and *Cancel* do the same (`LIFE-24`). There is no second X at the top, because it would
  mean something else; tapping beside the dialog closes it, and the mood still counts when the time is up. Tapping the mood opens it again.
  It closes by itself at the end. The seconds MUST follow the clock of the server, not of the device. With reduced motion the ring moves in steps.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
