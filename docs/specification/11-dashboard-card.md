# 11 – Dashboard card

> Status: **Draft**

One card for daily use: `custom:frisky-card`. It has no options. It shows the own view (`SRV-4`) of whoever is
signed in, so both partners can use the same dashboard.

- **CARD-1** The integration MUST serve the card and load it in the frontend by itself: no resource to add, no separate
  download, nothing from a CDN. After an update, browsers MUST get the new file (checksum in the address).
- **CARD-2** The card MUST take its data only from `subscribe_own`. For everybody who is not a partner it MUST be
  invisible and take up no space. While a dashboard is being edited it shows a short note instead, so that it can be
  found and moved.
- **CARD-3** The card shows the own mood, shared or not, with the time it ends as text and the time left as a ring, which runs out clockwise and evenly. Tapping it opens a
  dialog with the moods as large buttons, the duration, *Done*, *Cancel* and, with a mood set, *Clear mood*. The
  viewer's default duration (`LIFE-2`) MUST be preselected every time. Nothing MUST be sent before *Done* or
  *Clear mood*. No swipe gestures.
- **CARD-4** The result stands in an area like the mood, with a symbol in a circle. It is either *No match yet* or a match. The
  circle is grey, half filled once one of the two accepted, full once both did. While the viewer can answer, *Accept* and
  *Decline* are below it (`can_respond`). Below a match, the time it began or of the last answer and, on a line of its
  own, who accepted: the viewer, the partner by name, or both (`MATCH-16`). *No match yet* MUST NOT say why. An info
  button in the area explains the circle.
- **CARD-5** *Show my mood* and *Count our matches* are below the result, set off by space, without a heading.
  Each has its own info button that explains only this setting. Statistics (`STAT-19`) open
  in a dialog from a button with three bars at the top right. While not both partners count matches, the dialog says
  how to turn it on.
- **CARD-6** All texts MUST come from the translation files (section `common`, `I18N-2`). Exception: name and description
  in the card picker, for which Home Assistant offers no translation. The info button explains every part in plain words
  with an example. Times and durations follow the language, time format and time zone of the user's profile.
- **CARD-7** Names of moods are user content and MUST be inserted as text, never as HTML.
- **CARD-8** The card MUST recover by itself after a restart of Home Assistant or a lost connection. A rejected command
  MUST show the reason, and the card MUST go back to what is really set.
- **CARD-9** Everything MUST be usable at a width of 320 px without scrolling sideways, by keyboard, and in light and dark
  themes (theme variables only).
- **CARD-10** While both show their mood (`PRIV-10`), a button with a person at the top right of the own mood opens the other
  partner's mood in a dialog: name, symbol, time left as a ring, and when it ends, or that none is set. Otherwise the
  button MUST NOT be there, and an open dialog MUST close. Nothing says who switched it off.
- **CARD-11** Dialogs open at the top of the screen, with the title on the left and an X on the right.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
