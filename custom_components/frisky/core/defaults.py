"""Seed texts and default moods (MOOD-9, NOTIF-12, I18N-4, I18N-7).

All seed texts live in this one module so translators only touch one place per language.
Languages other than ``en`` and ``de`` need native review (I18N-8).
"""

from __future__ import annotations

from .models import Action, Mood, NotificationType
from .rules import normalize_moods

FALLBACK_LANGUAGE = "en"

_MOOD_NAMES: dict[str, tuple[str, str, str, str]] = {
    # not_tonight, yes_please, surprise_me, just_cuddle
    "en": ("Not tonight", "Yes please", "Surprise me", "Cuddle"),
    "de": ("Heute nicht", "Gerne", "Überrasch mich", "Kuscheln"),
    "es": ("Esta noche no", "Sí, por favor", "Sorpréndeme", "Mimos"),
    "fr": ("Pas ce soir", "Oui, volontiers", "Surprends-moi", "Câlin"),
    "it": ("Stasera no", "Sì, grazie", "Sorprendimi", "Coccole"),
    "nl": ("Vanavond niet", "Ja, graag", "Verras me", "Knuffelen"),
    "pt": ("Hoje não", "Sim, por favor", "Surpreende-me", "Miminhos"),
    "pl": ("Nie dziś", "Tak, chętnie", "Zaskocz mnie", "Przytulanie"),
}

_MESSAGES: dict[str, dict[NotificationType, str]] = {
    "en": {
        NotificationType.ACCEPT_PENDING: "You're in. Just one more yes to go …",
        NotificationType.MATCH: "It's a match 🔥",
        NotificationType.MATCH_ACCEPTED: "Match confirmed",
        NotificationType.MATCH_DECLINED: "Not tonight after all 💤",
        NotificationType.MATCH_ENDED: "Maybe another time 💤",
        NotificationType.PARTNER_CHOSE: "Your turn: pick your mood 😊",
        NotificationType.EXPIRY_REMINDER: "Your mood expires soon.",
        NotificationType.SELF_CONFIRMATION: "Your mood is set until {time}.",
        NotificationType.SUMMARY_WEEKLY: "This week: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "This month: {matches} 🔥",
    },
    "de": {
        NotificationType.ACCEPT_PENDING: "Du bist dabei. Jetzt fehlt nur noch ein Ja …",
        NotificationType.MATCH: "Es passt 🔥",
        NotificationType.MATCH_ACCEPTED: "Match bestätigt",
        NotificationType.MATCH_DECLINED: "Heute doch nicht 💤",
        NotificationType.MATCH_ENDED: "Vielleicht ein andermal 💤",
        NotificationType.PARTNER_CHOSE: "Du bist dran: Wähle deine Stimmung 😊",
        NotificationType.EXPIRY_REMINDER: "Deine Stimmung läuft bald ab.",
        NotificationType.SELF_CONFIRMATION: "Deine Stimmung gilt bis {time}.",
        NotificationType.SUMMARY_WEEKLY: "Diese Woche: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Diesen Monat: {matches} 🔥",
    },
    "es": {
        NotificationType.ACCEPT_PENDING: "Te apuntas. Solo falta un sí más …",
        NotificationType.MATCH: "¡Coincidís! 🔥",
        NotificationType.MATCH_ACCEPTED: "Coincidencia confirmada",
        NotificationType.MATCH_DECLINED: "Al final hoy no 💤",
        NotificationType.MATCH_ENDED: "Quizás en otro momento 💤",
        NotificationType.PARTNER_CHOSE: "Te toca: elige tu estado de ánimo 😊",
        NotificationType.EXPIRY_REMINDER: "Tu estado de ánimo caduca pronto.",
        NotificationType.SELF_CONFIRMATION: "Tu estado de ánimo está activo hasta las {time}.",
        NotificationType.SUMMARY_WEEKLY: "Esta semana: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Este mes: {matches} 🔥",
    },
    "fr": {
        NotificationType.ACCEPT_PENDING: "C'est oui pour toi. Il ne manque plus qu'un oui …",
        NotificationType.MATCH: "C'est un match 🔥",
        NotificationType.MATCH_ACCEPTED: "Match confirmé",
        NotificationType.MATCH_DECLINED: "Finalement pas ce soir 💤",
        NotificationType.MATCH_ENDED: "Une autre fois, peut-être 💤",
        NotificationType.PARTNER_CHOSE: "À toi : choisis ton humeur 😊",
        NotificationType.EXPIRY_REMINDER: "Ton humeur expire bientôt.",
        NotificationType.SELF_CONFIRMATION: "Ton humeur est active jusqu'à {time}.",
        NotificationType.SUMMARY_WEEKLY: "Cette semaine : {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Ce mois-ci : {matches} 🔥",
    },
    "it": {
        NotificationType.ACCEPT_PENDING: "Ci stai. Manca solo un altro sì …",
        NotificationType.MATCH: "È un match 🔥",
        NotificationType.MATCH_ACCEPTED: "Match confermato",
        NotificationType.MATCH_DECLINED: "Alla fine stasera no 💤",
        NotificationType.MATCH_ENDED: "Magari un'altra volta 💤",
        NotificationType.PARTNER_CHOSE: "Tocca a te: scegli il tuo umore 😊",
        NotificationType.EXPIRY_REMINDER: "Il tuo umore scade a breve.",
        NotificationType.SELF_CONFIRMATION: "Il tuo umore è attivo fino alle {time}.",
        NotificationType.SUMMARY_WEEKLY: "Questa settimana: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Questo mese: {matches} 🔥",
    },
    "nl": {
        NotificationType.ACCEPT_PENDING: "Jij doet mee. Nu nog één ja …",
        NotificationType.MATCH: "Het klikt 🔥",
        NotificationType.MATCH_ACCEPTED: "Match bevestigd",
        NotificationType.MATCH_DECLINED: "Vanavond toch niet 💤",
        NotificationType.MATCH_ENDED: "Misschien een andere keer 💤",
        NotificationType.PARTNER_CHOSE: "Jouw beurt: kies je stemming 😊",
        NotificationType.EXPIRY_REMINDER: "Je stemming verloopt binnenkort.",
        NotificationType.SELF_CONFIRMATION: "Je stemming staat tot {time}.",
        NotificationType.SUMMARY_WEEKLY: "Deze week: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Deze maand: {matches} 🔥",
    },
    "pt": {
        NotificationType.ACCEPT_PENDING: "Alinhas. Só falta mais um sim …",
        NotificationType.MATCH: "Há sintonia 🔥",
        NotificationType.MATCH_ACCEPTED: "Sintonia confirmada",
        NotificationType.MATCH_DECLINED: "Afinal hoje não 💤",
        NotificationType.MATCH_ENDED: "Talvez noutra altura 💤",
        NotificationType.PARTNER_CHOSE: "É a tua vez: escolhe o teu estado de espírito 😊",
        NotificationType.EXPIRY_REMINDER: "O teu estado de espírito expira em breve.",
        NotificationType.SELF_CONFIRMATION: "O teu estado de espírito está ativo até às {time}.",
        NotificationType.SUMMARY_WEEKLY: "Esta semana: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Este mês: {matches} 🔥",
    },
    "pl": {
        NotificationType.ACCEPT_PENDING: "Wchodzisz w to. Brakuje jeszcze tylko jednego „tak” …",
        NotificationType.MATCH: "Jest dopasowanie 🔥",
        NotificationType.MATCH_ACCEPTED: "Dopasowanie potwierdzone",
        NotificationType.MATCH_DECLINED: "Jednak nie dziś 💤",
        NotificationType.MATCH_ENDED: "Może innym razem 💤",
        NotificationType.PARTNER_CHOSE: "Twoja kolej: wybierz swój nastrój 😊",
        NotificationType.EXPIRY_REMINDER: "Twój nastrój wkrótce wygaśnie.",
        NotificationType.SELF_CONFIRMATION: "Twój nastrój jest ustawiony do {time}.",
        NotificationType.SUMMARY_WEEKLY: "W tym tygodniu: {matches} 🔥",
        NotificationType.SUMMARY_MONTHLY: "W tym miesiącu: {matches} 🔥",
    },
}


# What {matches} becomes: the number with the right word (I18N-12)
_MATCH_COUNT: dict[str, str] = {
    "en": "{count, plural, one {# match} other {# matches}}",
    "de": "{count, plural, one {# Match} other {# Matches}}",
    "es": "{count, plural, one {# coincidencia} other {# coincidencias}}",
    "fr": "{count, plural, one {# match} other {# matchs}}",
    "it": "{count, plural, one {# match} other {# match}}",
    "nl": "{count, plural, one {# match} other {# matches}}",
    "pt": "{count, plural, one {# sintonia} other {# sintonias}}",
    "pl": "{count, plural, one {# dopasowanie} few {# dopasowania} many {# dopasowań} other {# dopasowania}}",
}

# Placeholders a text may use; all others accept none (NOTIF-24)
MESSAGE_PLACEHOLDERS: dict[NotificationType, tuple[str, ...]] = {
    NotificationType.SELF_CONFIRMATION: ("time",),
    NotificationType.SUMMARY_WEEKLY: ("matches", "count"),
    NotificationType.SUMMARY_MONTHLY: ("matches", "count"),
}

_ACTION_LABELS: dict[str, tuple[str, str, str]] = {
    # accept, decline, extend (09-localization, action buttons)
    "en": ("Accept", "Decline", "Extend"),
    "de": ("Annehmen", "Ablehnen", "Verlängern"),
    "es": ("Aceptar", "Rechazar", "Prolongar"),
    "fr": ("Accepter", "Refuser", "Prolonger"),
    "it": ("Accetta", "Rifiuta", "Prolunga"),
    "nl": ("Accepteren", "Afwijzen", "Verlengen"),
    "pt": ("Aceitar", "Recusar", "Prolongar"),
    "pl": ("Przyjmij", "Odrzuć", "Przedłuż"),
}

# Texts seeded by v0.1.0 that v0.1.1 replaces, in all languages
OLD_MESSAGES = {
    "accept_pending": {
        "Accepted ✓ – waiting for your partner",
        "Angenommen ✓ – wartet auf deinen Schatz",
        "Aceptado ✓ – esperando a tu pareja",
        "Accepté ✓ – en attente de ta moitié",
        "Accettato ✓ – in attesa della tua dolce metà",
        "Geaccepteerd ✓ – wacht op je partner",
        "Aceite ✓ – à espera do teu par",
        "Przyjęte ✓ – czekamy na drugą połówkę",
    },
    "match_accepted": {
        "Match accepted 🎉",
        "Match angenommen 🎉",
        "Coincidencia aceptada 🎉",
        "Match accepté 🎉",
        "Match accettato 🎉",
        "Match geaccepteerd 🎉",
        "Sintonia aceite 🎉",
        "Dopasowanie przyjęte 🎉",
    },
    "match_declined": {
        "Match declined",
        "Match abgelehnt",
        "Coincidencia rechazada",
        "Match refusé",
        "Match rifiutato",
        "Match afgewezen",
        "Sintonia recusada",
        "Dopasowanie odrzucone",
    },
}


def _language(language: str) -> str:
    base = language.split("-", maxsplit=1)[0].lower()
    return base if base in _MOOD_NAMES else FALLBACK_LANGUAGE


def default_moods(language: str) -> tuple[Mood, ...]:
    """Return the neutral default mood set in the given language (MOOD-9, 02-moods §3)."""
    not_tonight, yes_please, surprise_me, just_cuddle = _MOOD_NAMES[_language(language)]
    return normalize_moods(
        (
            Mood("not_tonight", not_tonight, 0, "🧊", blocks_all=True),
            Mood("yes_please", yes_please, 1, "🔥", matches_with=frozenset({"surprise_me"})),
            Mood("surprise_me", surprise_me, 2, "🎲"),
            Mood("just_cuddle", just_cuddle, 3, "🤗"),
        )
    )


def default_messages(language: str) -> dict[NotificationType, str]:
    """Return seed notification messages in the given language (NOTIF-11, NOTIF-12)."""
    return dict(_MESSAGES[_language(language)])


def default_action_labels(language: str) -> dict[Action, str]:
    """Return seed labels for notification buttons in the given language (MATCH-9)."""
    accept, decline, extend = _ACTION_LABELS[_language(language)]
    return {
        Action.ACCEPT: accept,
        Action.DECLINE: decline,
        Action.EXTEND: extend,
    }


def match_count(language: str) -> str:
    """Return the plural form of "3 matches" in the given language (I18N-12)."""
    return _MATCH_COUNT[_language(language)]
