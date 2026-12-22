# 11 – Dashboard card

> Status: **Draft**

One card for daily use: `custom:frisky-card`. It has no options. It shows the own view (`SRV-4`) of whoever is
signed in, so both partners can use the same dashboard.

- **CARD-1** The integration MUST serve the card and load it in the frontend by itself: no resource to add, no separate
  download, nothing from a CDN. After an update, browsers MUST get the new file (checksum in the address).
- **CARD-2** The card MUST take its data only from `subscribe_own`. For everybody who is not a partner it MUST be
  invisible and take up no space. While a dashboard is being edited it shows a short note instead, so that it can be
  found and moved.
- **CARD-3** The card shows the own mood, shared or not, with the time left as text and as a ring. Tapping it opens a
  dialog with the moods as large buttons, the duration, *Done*, *Cancel* and, with a mood set, *Clear mood*. The
  viewer's default duration (`LIFE-2`) MUST be preselected every time. Nothing MUST be sent before *Done* or
  *Clear mood*. No swipe gestures.
- **CARD-4** The result MUST be shown with the time since when it applies, and with *I'm in* (`can_join`) or *Accept* and
  *Decline* (`can_respond`) if they are possible. An accepted match says whether the partner's answer is still open.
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

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
