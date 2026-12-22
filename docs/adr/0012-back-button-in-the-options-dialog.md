# ADR-0012: A back button in the options dialog

- Status: Accepted
- Date: 2026-12-22

## Context

The options are a menu with pages. Home Assistant shows only a close button in this dialog, and an integration cannot ask for
a back button. In real use, people opened a page, wanted to go back, closed the whole dialog and lost their changes. The
separate menu entry *Save and close* was not understood: each page already had a button to submit it.

## Decision

1. Every page stores its changes at once (CFG-8). Nothing is collected, *Save and close* is gone.
2. A small script, loaded like the card (ADR-0011), replaces the close button with a back button on the pages of this
   integration (CFG-12). Going back opens a new options flow at the page above and ends the old one.
3. The same script answers the question mark with a text of ours instead of a link to the website (CFG-14), because people
   looked for an explanation and ended up in the source code.
4. The same script shows the parts of the page *Moods* as tabs (CFG-17). Home Assistant has sections, but no tabs. All parts stay in
   one form, so *Save* stores all of them.

## Consequences

- The script relies on internals of the Home Assistant dialog. They can change with any release. It is written so that a
  change only removes the back button and the tabs; nothing can get lost, because every page is saved on its own.
- Dialogs of other integrations are not touched.
- Each saved page reloads the integration once.

## Alternatives considered

- A menu entry *Back* – only possible on menus, not on pages with fields.
- An own settings page – a second user interface to build and maintain for rarely used options.
