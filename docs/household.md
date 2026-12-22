# Families and other people in your home – who can see and change what

> Plain words, no technical knowledge needed. The binding rules are `SRV-1`, `ENT-7` and `PRIV-1` in the
> [specification](specification/06-entities-and-services.md); the scenario is `SC-60`.

## The short version

Only the two of you use Frisky. Everybody else in your home who has a Home Assistant account (children,
grandparents, a flatmate, a guest account, also another administrator) **cannot change anything** in it, and **sees no mood** unless you choose to
share it.

## An example: a family of four

Parent 1 and Parent 2 are a couple. They live with two children. Everybody has their own Home Assistant account and
the app on their phone.

| Person | Home Assistant account | Role in Frisky |
|--------|------------------------|---------------------------|
| Parent 1 | Administrator | Partner |
| Parent 2 | Administrator or ordinary user – both work | Partner |
| Child 1 | Ordinary user (**not** administrator) | none |
| Child 2 | Ordinary user (**not** administrator) | none |

What each of them can do:

| | Parent 1 | Parent 2 | Children |
|---|:---:|:---:|:---:|
| Install and set up Frisky, choose who the partners are | ✅ (administrator) | only if administrator | ❌ |
| Set, change or end **their own** mood | ✅ | ✅ | – |
| Change the **other partner's** mood, sharing, duration or answer | ❌ | ❌ | ❌ |
| Answer a match (*Accept* / *Decline*) | own only | own only | ❌ |
| See the other partner's mood | only if it is shared | only if it is shared | only if it is shared |
| Receive Frisky notifications | ✅ own phone | ✅ own phone | ❌ |

If a child tries anyway – through a dashboard, the app or the Home Assistant API – Home Assistant shows the message
*"Only the two of you can do this."* and nothing changes. A tapped notification button only counts when it comes from
the partner it was meant for.

## Set it up in four steps

1. **Accounts.** Give everybody their own Home Assistant account. Children and guests get an **ordinary** account:
   in *Settings → People → Users* leave **Administrator** switched off.
2. **Partners.** An administrator adds Frisky (*Settings → Devices & services*) and picks the two
   partners and their phones. Only administrators can open these settings, so nobody else can change who the
   partners are.
3. **Dashboard.** Add the [dashboard card](../README.md#dashboard-card) wherever you like. Each of you sees only your
   own mood, and children do not see the card at all.
4. **History.** Add the recorder and logbook settings from the README – **this step matters most**. Without them,
   everybody's *History* page shows **when** you had a match, and Home Assistant's database (and every backup) even
   keeps **which mood you picked** and **who tapped *Decline***, because Home Assistant writes down every action.

## What Home Assistant itself offers – and what it does not

Home Assistant knows only these roles:

- **Administrator** – can do everything, including all settings.
- **User** – can use dashboards and switch devices, but cannot open the settings.
- **Read-only** – can look but not switch. This one cannot be chosen in the normal settings screen.

Home Assistant has **no rules per device or per person** like "the children may not see this". Every account can
read every state, for example on the *History* page. That is why Frisky protects itself:

- **Changing:** Frisky checks every action itself. Only the partner concerned or an
  automation may act.
- **Seeing:** a mood is shown as *Unknown* to everybody – including the children – unless the partner turns on
  *Visible to everyone*. It says *Unknown* with and without a mood, so nobody can tell whether one is set.

## Good to know

- **Sharing means everybody can read it.** If you turn on *Visible to everyone*, the mood is visible to every account in your
  home, not just your partner, because Home Assistant cannot tell them apart. Hiding the card from the children's
  dashboard does not stop a determined teenager from finding it on the *History* page or through the API. Leave
  sharing off if that matters to you.
- **Administrators can see everything.** Anyone with an administrator account can read Frisky's files and
  backups. In Frisky itself they cannot act for you, but they could write an automation that does. Only give administrator rights to people you
  trust with that.
- **Being an administrator does not make a partner more powerful.** A partner who is also an administrator can still
  change only their own mood through Frisky.
- **Automations still work.** Automations and scripts run without a person behind them and may act for either
  partner, so you can, for example, end both moods at a fixed time.
- **One couple per Home Assistant.** Frisky can be set up once (CFG-1). Everybody else in the
  household, including grown-up children with partners, counts as "anybody else".
