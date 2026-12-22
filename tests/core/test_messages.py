"""Tests for message formatting with plural forms (I18N-12)."""

from __future__ import annotations

import pytest

from custom_components.frisky.core.defaults import default_messages, match_count
from custom_components.frisky.core.messages import format_message, is_valid, plural_category
from custom_components.frisky.core.models import NotificationType


def _summary(template: str, count: str, language: str) -> str:
    """Fill a summary the way the notifier does."""
    matches = format_message(match_count(language), {"count": count}, language)
    return format_message(template, {"count": count, "matches": matches}, language)


@pytest.mark.parametrize(
    ("language", "count", "expected"),
    [
        ("en", 0, "other"),
        ("en", 1, "one"),
        ("en", 2, "other"),
        ("de", 1, "one"),
        ("de", 6, "other"),
        ("fr", 0, "one"),
        ("fr", 1, "one"),
        ("fr", 2, "other"),
        ("pl", 1, "one"),
        ("pl", 2, "few"),
        ("pl", 4, "few"),
        ("pl", 5, "many"),
        ("pl", 12, "many"),
        ("pl", 22, "few"),
        ("pl", 25, "many"),
        ("pt", 1, "one"),
        ("xx", 1, "one"),
    ],
)
def test_plural_category(language: str, count: int, expected: str) -> None:
    assert plural_category(language, count) == expected


def test_singular_and_plural() -> None:
    template = "This month: {count, plural, one {# match} other {# matches}} 🔥"
    assert format_message(template, {"count": "1"}, "en") == "This month: 1 match 🔥"
    assert format_message(template, {"count": "6"}, "en") == "This month: 6 matches 🔥"


def test_polish_three_forms() -> None:
    template = (
        "W tym miesiącu: {count, plural, one {# dopasowanie} few {# dopasowania} "
        "many {# dopasowań} other {# dopasowania}} 🔥"
    )
    assert format_message(template, {"count": "1"}, "pl").endswith("1 dopasowanie 🔥")
    assert format_message(template, {"count": "3"}, "pl").endswith("3 dopasowania 🔥")
    assert format_message(template, {"count": "7"}, "pl").endswith("7 dopasowań 🔥")


def test_missing_category_falls_back_to_other() -> None:
    template = "{count, plural, other {# Matches}}"
    assert format_message(template, {"count": "1"}, "de") == "1 Matches"


def test_simple_placeholders_and_unknown_ones() -> None:
    assert format_message("Until {time}.", {"time": "23:00"}, "en") == "Until 23:00."
    assert format_message("Hello {name}", {}, "en") == "Hello {name}"


def test_plural_without_value_is_left_alone() -> None:
    template = "{count, plural, one {# match} other {# matches}}"
    assert format_message(template, {}, "en") == template


def test_non_numeric_value_uses_other() -> None:
    template = "{count, plural, one {# match} other {# matches}}"
    assert format_message(template, {"count": "many"}, "en") == "many matches"


@pytest.mark.parametrize("language", ["en", "de", "es", "fr", "it", "nl", "pt", "pl"])
def test_seed_summaries_handle_singular_and_plural(language: str) -> None:
    template = default_messages(language)[NotificationType.SUMMARY_MONTHLY]
    assert "plural" not in template  # NOTIF-24: nobody has to edit that
    one = _summary(template, "1", language)
    many = _summary(template, "5", language)
    assert "{" not in one
    assert "{" not in many
    assert " 1 " in one
    assert " 5 " in many


def test_german_singular() -> None:
    template = default_messages("de")[NotificationType.SUMMARY_MONTHLY]
    assert _summary(template, "1", "de") == "Diesen Monat: 1 Match 🔥"
    assert _summary(template, "2", "de") == "Diesen Monat: 2 Matches 🔥"


@pytest.mark.parametrize("language", ["en", "de", "es", "fr", "it", "nl", "pt", "pl"])
def test_seed_texts_are_gender_neutral(language: str) -> None:
    gendered = ("Partnerin", "deinen Partner", "ton partenaire", "il tuo partner", "Twój partner")
    text = " ".join(default_messages(language).values())
    assert not any(word.lower() in text.lower() for word in gendered)


@pytest.mark.parametrize(
    ("text", "valid"),
    [
        ("No placeholder", True),
        ("{matches} so far, {count}", True),
        ("{count, plural, one {# match} other {# matches}}", True),  # texts of 0.1.1
        ("{count, plural, one {# match}}", False),
        ("{size, plural, other {#}}", False),
        ("{match}", False),
        ("{count", False),
        ("count}", False),
        ("{}", False),
    ],
)
def test_sc_96_broken_placeholders_are_found(text: str, *, valid: bool) -> None:
    assert is_valid(text, ("matches", "count")) is valid
