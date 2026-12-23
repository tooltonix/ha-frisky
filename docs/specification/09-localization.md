# 09 – Localization

> Status: **Draft**

Frisky is meant to be usable worldwide. English is the source language; every user-facing string is translatable.

## 1. Requirements

- **I18N-1** Code, identifiers, comments, logs, commit messages and repository documentation MUST be in English.
- **I18N-2** All UI strings MUST come from `strings.json` / `translations/<lang>.json`, following Home Assistant conventions.
  `strings.json` is the English source; `translations/en.json` is generated from it.
- **I18N-3** English (`en`) is the source and fallback language. The first release SHOULD ship the languages in §2.
  Language codes MUST match the codes used by the Home Assistant frontend.
- **I18N-4** Default mood names and default notification texts are seeded in the HA language at setup time (`MOOD-9`, `NOTIF-12`),
  then treated as user content and never re-translated. If the HA language has no seed texts, English MUST be used.
- **I18N-5** Fixed states (`not_set`, outcome values) MUST use entity translation keys (`state` translations).
- **I18N-6** Contributions of further languages are welcome via pull request; English is the fallback.
- **I18N-7** Seed texts (§3) MUST live in a single data file in the integration (e.g. `seed_texts.py` or `seed/<lang>.json`),
  not scattered through code, so translators only touch one place per language.
- **I18N-8** Translations other than English and German MUST be marked *needs native review* in this document until a native
  speaker has confirmed them.
- **I18N-9** Strings MUST NOT be built by concatenating translated fragments; use placeholders (`{name}`) for variable parts.
- **I18N-10** Emojis in seed texts are language-independent and MUST be identical across languages.
- **I18N-12** Texts with a number MUST use plural forms: `{count, plural, one {# match} other {# matches}}`
  (ICU MessageFormat subset, `#` = the number). Plural categories follow the CLDR rules of the seed language
  (e.g. Polish `one`/`few`/`many`). The seed language is stored with the options (`language`).
  This applies to the word behind `{matches}` (`NOTIF-24`); texts the couple edits MUST NOT contain it. Translation files MUST NOT contain plural forms, because Home Assistant cannot parse
  them there and logs an error; use a wording that needs none (`Matches: {count}`).
- **I18N-13** All texts MUST be gender-neutral: no gendered word for the other person. Use neutral nouns
  (e.g. *Schatz*, *pareja*, *ta moitié*, *la tua dolce metà*, *druga połówka*) or address the reader directly.
- **I18N-14** Every `{placeholder}` in a flow step's texts (title, description, labels, field descriptions) MUST be
  supplied by that step's `description_placeholders`, otherwise Home Assistant shows *translation error*. Labels that
  name a token for the user (e.g. `{time}`) supply the token itself as its value.
  The title of a menu MUST NOT contain a placeholder: Home Assistant fills them only in the text below it.
- **I18N-11** User-facing texts (UI, notifications, README, [concept](../concept.md)) MUST use the plain terms below, never
  internal terms such as *outcome*, *episode*, *debounce* or *blocking*.

| Internal term | English UI | German UI |
|---------------|------------|-----------|
| mood | Mood | Stimmung |
| outcome | Result | Ergebnis |
| `none` | No match yet | Noch kein Match |
| `match` | Match 🔥 | Match 🔥 |
| `match_ended` | Match over | Match vorbei |
| accept / decline (action) | Accept / Decline | Annehmen / Ablehnen |
| one partner accepted | Match accepted | Match angenommen |
| `match_accepted` | Match confirmed | Match bestätigt |
| `match_declined` | Match declined | Match abgelehnt |
| match protection | Match time | Match-Zeit |
| share | Show my mood | Meine Stimmung zeigen |
| quiet hours | Quiet hours | Ruhezeiten |
| expiry reminder / extend | Expires soon / Extend | Läuft bald ab / Verlängern |
| debounce | Wait before sending a push | Kurz warten, bevor ein Push rausgeht |
| default duration | Mood lasts | Stimmung gilt |
| self confirmation | Confirm my mood to me | Mir bestätigen, dass meine Stimmung aktiv ist |
| blocking mood | Always means no | Heißt immer nein |
| statistics consent | Count our matches | Unsere Matches zählen |
| `choice_push` | Push when {name} chooses | Push, wenn {name} wählt |
| waiting time after a choice | Active in 42 seconds | Aktiv in 42 Sekunden |

## 2. Target languages for the first release

| Code | Language | Status |
|------|----------|--------|
| `en` | English | Source |
| `de` | German | Reviewed (maintainer) |
| `es` | Spanish | UI and seed texts complete; needs native review |
| `fr` | French | UI and seed texts complete; needs native review |
| `it` | Italian | UI and seed texts complete; needs native review |
| `nl` | Dutch | UI and seed texts complete; needs native review |
| `pt` | Portuguese | UI and seed texts complete; needs native review |
| `pl` | Polish | UI and seed texts complete; needs native review |

## 3. Default texts

### Mood names

| `mood_id` | en | de | es | fr | it | nl | pt | pl |
|-----------|----|----|----|----|----|----|----|----|
| `not_tonight` | Not tonight | Heute nicht | Esta noche no | Pas ce soir | Stasera no | Vanavond niet | Hoje não | Nie dziś |
| `yes_please` | Yes please | Gerne | Sí, por favor | Oui, volontiers | Sì, grazie | Ja, graag | Sim, por favor | Tak, chętnie |
| `surprise_me` | Surprise me | Überrasch mich | Sorpréndeme | Surprends-moi | Sorprendimi | Verras me | Surpreende-me | Zaskocz mnie |
| `just_cuddle` | Cuddle | Kuscheln | Mimos | Câlin | Coccole | Knuffelen | Miminhos | Przytulanie |

### Notification messages

Titles are empty by default in all languages (`NOTIF-11`).

| Type | en | de |
|------|----|----|
| `accept_pending` | You're in. Just one more yes to go … | Du bist dabei. Jetzt fehlt nur noch ein Ja … |
| `match` | It's a match 🔥 | Es passt 🔥 |
| `match_accepted` | Match confirmed | Match bestätigt |
| `match_declined` | Not tonight after all 💤 | Heute doch nicht 💤 |
| `match_ended` | Maybe another time 💤 | Vielleicht ein andermal 💤 |
| `partner_chose` | Your turn: pick your mood 😊 | Du bist dran: Wähle deine Stimmung 😊 |
| `expiry_reminder` | Your mood expires soon. | Deine Stimmung läuft bald ab. |
| `self_confirmation` | Your mood is set until {time}. | Deine Stimmung gilt bis {time}. |

| Type | es | fr | it |
|------|----|----|----|
| `accept_pending` | Te apuntas. Solo falta un sí más … | C'est oui pour toi. Il ne manque plus qu'un oui … | Ci stai. Manca solo un altro sì … |
| `match` | ¡Coincidís! 🔥 | C'est un match 🔥 | È un match 🔥 |
| `match_accepted` | Coincidencia confirmada | Match confirmé | Match confermato |
| `match_declined` | Al final hoy no 💤 | Finalement pas ce soir 💤 | Alla fine stasera no 💤 |
| `match_ended` | Quizás en otro momento 💤 | Une autre fois, peut-être 💤 | Magari un'altra volta 💤 |
| `partner_chose` | Te toca: elige tu estado de ánimo 😊 | À toi : choisis ton humeur 😊 | Tocca a te: scegli il tuo umore 😊 |
| `expiry_reminder` | Tu estado de ánimo caduca pronto. | Ton humeur expire bientôt. | Il tuo umore scade a breve. |
| `self_confirmation` | Tu estado de ánimo está activo hasta las {time}. | Ton humeur est active jusqu'à {time}. | Il tuo umore è attivo fino alle {time}. |

| Type | nl | pt | pl |
|------|----|----|----|
| `accept_pending` | Jij doet mee. Nu nog één ja … | Alinhas. Só falta mais um sim … | Wchodzisz w to. Brakuje jeszcze tylko jednego „tak” … |
| `match` | Het klikt 🔥 | Há sintonia 🔥 | Jest dopasowanie 🔥 |
| `match_accepted` | Match bevestigd | Sintonia confirmada | Dopasowanie potwierdzone |
| `match_declined` | Vanavond toch niet 💤 | Afinal hoje não 💤 | Jednak nie dziś 💤 |
| `match_ended` | Misschien een andere keer 💤 | Talvez noutra altura 💤 | Może innym razem 💤 |
| `partner_chose` | Jouw beurt: kies je stemming 😊 | É a tua vez: escolhe o teu estado de espírito 😊 | Twoja kolej: wybierz swój nastrój 😊 |
| `expiry_reminder` | Je stemming verloopt binnenkort. | O teu estado de espírito expira em breve. | Twój nastrój wkrótce wygaśnie. |
| `self_confirmation` | Je stemming staat tot {time}. | O teu estado de espírito está ativo até às {time}. | Twój nastrój jest ustawiony do {time}. |

### Action buttons (`MATCH-9`)

| Action | en | de | es | fr | it | nl | pt | pl |
|--------|----|----|----|----|----|----|----|----|
| accept | Accept | Annehmen | Aceptar | Accepter | Accetta | Accepteren | Aceitar | Przyjmij |
| decline | Decline | Ablehnen | Rechazar | Refuser | Rifiuta | Afwijzen | Recusar | Odrzuć |
| extend | Extend | Verlängern | Prolongar | Prolonger | Prolunga | Verlengen | Prolongar | Przedłuż |

### Statistics summary (`STAT-15`, `I18N-12`)

| Key | en | de |
|-----|----|----|
| `summary_weekly` | This week: {matches} 🔥 | Diese Woche: {matches} 🔥 |
| `summary_monthly` | This month: {matches} 🔥 | Diesen Monat: {matches} 🔥 |
| `{matches}` | {count, plural, one {# match} other {# matches}} | {count, plural, one {# Match} other {# Matches}} |

Other languages follow the same pattern (see `core/defaults.py`); Polish uses `one`, `few` and `many`.
Example: German *Diesen Monat: 1 Match 🔥* / *Diesen Monat: 6 Matches 🔥*.

## 4. Open questions

- **Q-I18N-1** Portuguese: ship `pt` (European) only, or also `pt-BR`? The table above uses European Portuguese.
- **Q-I18N-2** Use a translation platform (e.g. Weblate/Lokalise) once more than a handful of languages exist?
- **Q-I18N-3** *(resolved by I18N-13)* Gender-neutral wording.

## Related issues

<!-- Maintained per docs/guidelines/issue-tracking.md. Format: - #<number> – <short title> (<IDs>) – <status> -->

_None yet._
