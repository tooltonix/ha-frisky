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
| 🔥 Yes please | I'd like to. |
| 🎲 Surprise me | I'd like to, you decide how. |
| 🤗 Cuddle | Just cuddling tonight. |

You can rename these, add your own and delete the ones you don't need.

**2. Frisky compares your moods. It is a match, or it is not:**

| Result | When (with the moods above) | What you get |
|--------|-----------------------------|--------------|
| 🔥 **Match** | You both want to (*Yes please* or *Surprise me*), or you both picked *Cuddle*. | Both phones: "It's a match 🔥" with **Accept** and **Decline** |
| **No match yet** | Anything else – for example one of you said *Not tonight*, or has not picked anything. | Nothing. Nobody finds out why. |

*Not tonight* always means no match, and *Cuddle* only ever matches *Cuddle*. For every other mood, including your own,
you can choose what it matches with. At first, every yes matches every yes.

**3. Your mood stays private.** Your partner never sees what you picked – only the result. If you both want to,
you can switch on *Visible to everyone*: then the person symbol on the card opens the other one's mood. Everybody else who uses your
Home Assistant can see it then, too.

## A typical evening

| Time | What happens | Push |
|------|--------------|------|
| 18:00 | You pick 🔥 *Yes please*. You set it to last 2 hours. | – |
| 19:30 | Your partner picks 🎲 *Surprise me*. | Both: "It's a match 🔥" with two buttons, **Accept** and **Decline** |
| 19:45 | Your partner taps **Accept**. Your card shows it. | Only your partner: "You're in. Just one more yes to go …" |
| 19:50 | You tap *Accept*. | Both: "Match confirmed" – it's a date |

If one of you taps **Decline** instead, the other gets "Not tonight after all 💤" – one no is enough – and the one who declined
just sees the message disappear. If nobody taps anything, the match simply runs out later and the message disappears
from both phones, without a new one. If one of you actively changes to 🧊 *Not tonight* during a match, both get
"Maybe another time 💤" – without saying who changed.

## Good to know

- **Moods expire.** After 15 minutes, unless you pick 30 minutes or 1 or 2 hours (or until the daily reset) on the dashboard. You can change it while the mood is active: the new time counts from that moment. The next mood starts with 15 minutes again. For longer moods, Frisky asks half an hour before the end if you want to extend.
- **A yes can be taken back.** As long as the other one has not answered, *Take back* on the card undoes your *Accept*. There is no message about it.
- **A match gets time.** If you set your moods hours apart, the earlier one could expire right after the match. So when a match happens (or is accepted), both moods automatically stay active for at least 30 more minutes. Your card then says *extended by the match*. The match ends with the first of your two moods; the card shows when.
- **New mood, new match.** If you pick another mood during a match, your card shows no match at once. A minute later Frisky compares again. If it still fits, you both get a new match and answer again.
- When a match simply runs out, you get no message.
- **Quiet hours.** Set up to three time windows when Frisky must not disturb you (work, night). Messages wait and arrive afterwards – but only if they are still true.
- **One minute to change your mind.** After you pick a mood, a ring on your card runs out. Until then nobody notices anything: *Cancel* brings back what was set before, *Apply now* skips the wait. If the other one is still choosing, Frisky waits for them too.
- **A nudge to choose, if you both want it.** With *Push when Sam chooses* you get a message once Sam has picked a mood and you have not. It never says which one, and nothing comes for *Not tonight*. It only works if you have both turned it on.
- **Few messages.** On a typical evening you get two or three messages, and each one replaces the previous one – your phone only ever shows the latest.
- **Statistics, if you both want.** Frisky can count your matches (when, how often, how many were accepted) – only with both of you agreeing, and either of you can delete it at any time.
- **Only the two of you.** Children, guests and everybody else at home cannot change your moods or settings, and they see *Unknown* unless you share. More: [Families and other people in your home](household.md).
- **Everything stays at home.** No cloud, no external service – only your own Home Assistant and its app.

## What Frisky deliberately does not do

- It never tells your partner your mood unless you share it.
- It never says who caused a change.
- It never stores which mood anyone picked in the statistics.
