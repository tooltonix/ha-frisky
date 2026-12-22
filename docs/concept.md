# How Frisky works – in plain words

> Audience: everyone. No technical knowledge needed. The precise rules are in the [specification](specification/00-overview.md);
> if this page and the specification ever disagree, the specification wins.

## The idea in one sentence

You and your partner each tell Frisky how you feel about tonight – and Frisky only tells you both when it fits.

## Three things to know

**1. You pick a mood.** For example:

| Mood | Meaning |
|------|---------|
| 🧊 Not tonight | No, thanks. |
| 🤷 Maybe | Not sure yet – could be talked into it. |
| 🔥 Yes please | I'd like to. |
| 🎲 Surprise me | I'd like to, you decide how. |

You can rename these, add your own and delete the ones you don't need.

**2. Frisky compares your moods and finds one of three results:**

| Result | When (with the moods above) | What you get |
|--------|-----------------------------|--------------|
| 🔥 **Match** | You both want to (*Yes please* or *Surprise me*). | Both phones: "It's a match 🔥" |
| 😏 **Nudge** | At least one of you said *Maybe* and nobody said *Not tonight*. | Whoever said *Maybe*: "Your partner is in the mood 😏" with a button **I'm in** |
| – **No match** | Anything else – for example one of you said *Not tonight*. | Nothing. Nobody finds out why. |

If you both said *Maybe*, you both get the nudge, and it is a match once both of you tap **I'm in**. If only one of you
said *Maybe*, the other one gets no push.

These results are fixed. Only for moods you add yourself do you decide what they fit with. *Not tonight* always means
no match.

**3. Your mood stays private.** Your partner never sees what you picked – only the result. If you both want to,
you can switch on *Show my mood*.

## A typical evening

| Time | What happens | Push |
|------|--------------|------|
| 18:00 | You pick 🔥 *Yes please*. You set it to last 4 hours. | – |
| 20:30 | Your partner picks 🤷 *Maybe*. | Only your partner: "Your partner is in the mood 😏" with **I'm in** |
| 20:45 | Your partner taps **I'm in**. | Both: "It's a match 🔥" with two buttons, **Accept** and **Decline** |
| 20:50 | You tap *Accept*. | Only you: "Accepted ✓ – waiting for your partner" (your partner doesn't see it) |
| 20:55 | Your partner taps *Accept* too. | Both: "Match accepted 🎉" – it's a date |

If one of you taps **Decline** instead, the other gets "Match declined" – one no is enough – and the one who declined
just sees the message disappear. If nobody taps anything, the match simply runs out later and the message disappears
from both phones, without a new one. If one of you actively changes to 🧊 *Not tonight* during a match, both get
"Maybe another time 💤" – without saying who changed.

## Good to know

- **Moods expire.** After 15 minutes, unless you pick 30 minutes or 1, 2 or 4 hours (or until the daily reset) on the dashboard. You can change it while the mood is active: the new time counts from that moment. The next mood starts with 30 minutes again. For longer moods, Frisky asks half an hour before the end if you want to extend.
- **A match gets time.** If you set your moods hours apart, the earlier one could expire right after the match. So when a match happens (or is accepted), both moods automatically stay active for at least 2 more hours. When a match simply runs out, you get no message.
- **Quiet hours.** Set up to three time windows when Frisky must not disturb you (work, night). Messages wait and arrive afterwards – but only if they are still true.
- **One minute to change your mind.** Frisky waits a minute after every change before it compares, so a quick correction does not trigger a push.
- **Few messages.** On a typical evening you get two or three messages, and each one replaces the previous one – your phone only ever shows the latest.
- **Statistics, if you both want.** Frisky can count your matches (when, how often, how many were accepted) – only with both of you agreeing, and either of you can delete it at any time.
- **Only the two of you.** Children, guests and everybody else at home cannot change your moods or settings, and they see *Unknown* unless you share. More: [Families and other people in your home](household.md).
- **Everything stays at home.** No cloud, no external service – only your own Home Assistant and its app.

## What Frisky deliberately does not do

- It never tells your partner your mood unless you share it.
- It never says who caused a change.
- It never stores which mood anyone picked in the statistics.
