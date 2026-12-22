"""Seed texts and default moods (MOOD-9, NOTIF-12, I18N-4, I18N-7).

All seed texts live in this one module so translators only touch one place per language.
Languages other than ``en`` and ``de`` need native review (I18N-8).
"""

from __future__ import annotations

from .models import Action, Mood, NotificationType
from .rules import normalize_moods

FALLBACK_LANGUAGE = "en"

_MOOD_NAMES: dict[str, tuple[str, str, str, str]] = {
    # not_tonight, maybe, yes_please, surprise_me
    "en": ("Not tonight", "Maybe", "Yes please", "Surprise me"),
    "de": ("Heute nicht", "Vielleicht", "Gerne", "Überrasch mich"),
    "es": ("Esta noche no", "Quizás", "Sí, por favor", "Sorpréndeme"),
    "fr": ("Pas ce soir", "Peut-être", "Oui, volontiers", "Surprends-moi"),
    "it": ("Stasera no", "Forse", "Sì, grazie", "Sorprendimi"),
    "nl": ("Vanavond niet", "Misschien", "Ja, graag", "Verras me"),
    "pt": ("Hoje não", "Talvez", "Sim, por favor", "Surpreende-me"),
    "pl": ("Nie dziś", "Może", "Tak, chętnie", "Zaskocz mnie"),
}

_MESSAGES: dict[str, dict[NotificationType, str]] = {
    "en": {
        NotificationType.NUDGE: "Your partner is in the mood 😏",
        NotificationType.ACCEPT_PENDING: "Accepted ✓ – waiting for your partner",
        NotificationType.MATCH: "It's a match 🔥",
        NotificationType.MATCH_ACCEPTED: "Match accepted 🎉",
        NotificationType.MATCH_DECLINED: "Match declined",
        NotificationType.MATCH_ENDED: "Maybe another time 💤",
        NotificationType.EXPIRY_REMINDER: "Your mood expires soon.",
        NotificationType.SELF_CONFIRMATION: "Your mood is set until {time}.",
        NotificationType.SUMMARY_WEEKLY: "This week: {count, plural, one {# match} other {# matches}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "This month: {count, plural, one {# match} other {# matches}} 🔥",
    },
    "de": {
        NotificationType.NUDGE: "Dein Schatz hätte Lust 😏",
        NotificationType.ACCEPT_PENDING: "Angenommen ✓ – wartet auf deinen Schatz",
        NotificationType.MATCH: "Es passt 🔥",
        NotificationType.MATCH_ACCEPTED: "Match angenommen 🎉",
        NotificationType.MATCH_DECLINED: "Match abgelehnt",
        NotificationType.MATCH_ENDED: "Vielleicht ein andermal 💤",
        NotificationType.EXPIRY_REMINDER: "Deine Stimmung läuft bald ab.",
        NotificationType.SELF_CONFIRMATION: "Deine Stimmung gilt bis {time}.",
        NotificationType.SUMMARY_WEEKLY: "Diese Woche: {count, plural, one {# Match} other {# Matches}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Diesen Monat: {count, plural, one {# Match} other {# Matches}} 🔥",
    },
    "es": {
        NotificationType.NUDGE: "A tu pareja le apetece 😏",
        NotificationType.ACCEPT_PENDING: "Aceptado ✓ – esperando a tu pareja",
        NotificationType.MATCH: "¡Coincidís! 🔥",
        NotificationType.MATCH_ACCEPTED: "Coincidencia aceptada 🎉",
        NotificationType.MATCH_DECLINED: "Coincidencia rechazada",
        NotificationType.MATCH_ENDED: "Quizás en otro momento 💤",
        NotificationType.EXPIRY_REMINDER: "Tu estado de ánimo caduca pronto.",
        NotificationType.SELF_CONFIRMATION: "Tu estado de ánimo está activo hasta las {time}.",
        NotificationType.SUMMARY_WEEKLY: "Esta semana: {count, plural, one {# coincidencia} other {# coincidencias}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Este mes: {count, plural, one {# coincidencia} other {# coincidencias}} 🔥",
    },
    "fr": {
        NotificationType.NUDGE: "Ta moitié en a envie 😏",
        NotificationType.ACCEPT_PENDING: "Accepté ✓ – en attente de ta moitié",
        NotificationType.MATCH: "C'est un match 🔥",
        NotificationType.MATCH_ACCEPTED: "Match accepté 🎉",
        NotificationType.MATCH_DECLINED: "Match refusé",
        NotificationType.MATCH_ENDED: "Une autre fois, peut-être 💤",
        NotificationType.EXPIRY_REMINDER: "Ton humeur expire bientôt.",
        NotificationType.SELF_CONFIRMATION: "Ton humeur est active jusqu'à {time}.",
        NotificationType.SUMMARY_WEEKLY: "Cette semaine : {count, plural, one {# match} other {# matchs}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Ce mois-ci : {count, plural, one {# match} other {# matchs}} 🔥",
    },
    "it": {
        NotificationType.NUDGE: "La tua dolce metà ne ha voglia 😏",
        NotificationType.ACCEPT_PENDING: "Accettato ✓ – in attesa della tua dolce metà",
        NotificationType.MATCH: "È un match 🔥",
        NotificationType.MATCH_ACCEPTED: "Match accettato 🎉",
        NotificationType.MATCH_DECLINED: "Match rifiutato",
        NotificationType.MATCH_ENDED: "Magari un'altra volta 💤",
        NotificationType.EXPIRY_REMINDER: "Il tuo umore scade a breve.",
        NotificationType.SELF_CONFIRMATION: "Il tuo umore è attivo fino alle {time}.",
        NotificationType.SUMMARY_WEEKLY: "Questa settimana: {count, plural, one {# match} other {# match}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Questo mese: {count, plural, one {# match} other {# match}} 🔥",
    },
    "nl": {
        NotificationType.NUDGE: "Je partner heeft zin 😏",
        NotificationType.ACCEPT_PENDING: "Geaccepteerd ✓ – wacht op je partner",
        NotificationType.MATCH: "Het klikt 🔥",
        NotificationType.MATCH_ACCEPTED: "Match geaccepteerd 🎉",
        NotificationType.MATCH_DECLINED: "Match afgewezen",
        NotificationType.MATCH_ENDED: "Misschien een andere keer 💤",
        NotificationType.EXPIRY_REMINDER: "Je stemming verloopt binnenkort.",
        NotificationType.SELF_CONFIRMATION: "Je stemming staat tot {time}.",
        NotificationType.SUMMARY_WEEKLY: "Deze week: {count, plural, one {# match} other {# matches}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Deze maand: {count, plural, one {# match} other {# matches}} 🔥",
    },
    "pt": {
        NotificationType.NUDGE: "O teu par está com vontade 😏",
        NotificationType.ACCEPT_PENDING: "Aceite ✓ – à espera do teu par",
        NotificationType.MATCH: "Há sintonia 🔥",
        NotificationType.MATCH_ACCEPTED: "Sintonia aceite 🎉",
        NotificationType.MATCH_DECLINED: "Sintonia recusada",
        NotificationType.MATCH_ENDED: "Talvez noutra altura 💤",
        NotificationType.EXPIRY_REMINDER: "O teu estado de espírito expira em breve.",
        NotificationType.SELF_CONFIRMATION: "O teu estado de espírito está ativo até às {time}.",
        NotificationType.SUMMARY_WEEKLY: "Esta semana: {count, plural, one {# sintonia} other {# sintonias}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "Este mês: {count, plural, one {# sintonia} other {# sintonias}} 🔥",
    },
    "pl": {
        NotificationType.NUDGE: "Twoja druga połówka ma ochotę 😏",
        NotificationType.ACCEPT_PENDING: "Przyjęte ✓ – czekamy na drugą połówkę",
        NotificationType.MATCH: "Jest dopasowanie 🔥",
        NotificationType.MATCH_ACCEPTED: "Dopasowanie przyjęte 🎉",
        NotificationType.MATCH_DECLINED: "Dopasowanie odrzucone",
        NotificationType.MATCH_ENDED: "Może innym razem 💤",
        NotificationType.EXPIRY_REMINDER: "Twój nastrój wkrótce wygaśnie.",
        NotificationType.SELF_CONFIRMATION: "Twój nastrój jest ustawiony do {time}.",
        NotificationType.SUMMARY_WEEKLY: "W tym tygodniu: {count, plural, one {# dopasowanie} few {# dopasowania} many {# dopasowań} other {# dopasowania}} 🔥",
        NotificationType.SUMMARY_MONTHLY: "W tym miesiącu: {count, plural, one {# dopasowanie} few {# dopasowania} many {# dopasowań} other {# dopasowania}} 🔥",
    },
}


_ACTION_LABELS: dict[str, tuple[str, str, str, str]] = {
    # accept, decline, im_in, extend (09-localization, action buttons)
    "en": ("Accept", "Decline", "I'm in", "Extend"),
    "de": ("Annehmen", "Ablehnen", "Bin dabei", "Verlängern"),
    "es": ("Aceptar", "Rechazar", "Me apunto", "Prolongar"),
    "fr": ("Accepter", "Refuser", "Je suis partant", "Prolonger"),
    "it": ("Accetta", "Rifiuta", "Ci sto", "Prolunga"),
    "nl": ("Accepteren", "Afwijzen", "Ik doe mee", "Verlengen"),
    "pt": ("Aceitar", "Recusar", "Alinho", "Prolongar"),
    "pl": ("Przyjmij", "Odrzuć", "Wchodzę w to", "Przedłuż"),
}


def _language(language: str) -> str:
    base = language.split("-", maxsplit=1)[0].lower()
    return base if base in _MOOD_NAMES else FALLBACK_LANGUAGE


def default_moods(language: str) -> tuple[Mood, ...]:
    """Return the neutral default mood set in the given language (MOOD-9, 02-moods §3)."""
    not_tonight, maybe, yes_please, surprise_me = _MOOD_NAMES[_language(language)]
    return normalize_moods(  # adds the fixed rules (MATCH-17)
        (
            Mood("not_tonight", not_tonight, 0, "🧊", blocks_all=True),
            Mood("maybe", maybe, 1, "🤷"),
            Mood("yes_please", yes_please, 2, "🔥"),
            Mood("surprise_me", surprise_me, 3, "🎲"),
        )
    )


def default_messages(language: str) -> dict[NotificationType, str]:
    """Return seed notification messages in the given language (NOTIF-11, NOTIF-12)."""
    return dict(_MESSAGES[_language(language)])


def default_action_labels(language: str) -> dict[Action, str]:
    """Return seed labels for notification buttons in the given language (MATCH-9)."""
    accept, decline, im_in, extend = _ACTION_LABELS[_language(language)]
    return {
        Action.ACCEPT: accept,
        Action.DECLINE: decline,
        Action.IM_IN: im_in,
        Action.EXTEND: extend,
    }
