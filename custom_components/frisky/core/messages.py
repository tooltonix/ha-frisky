"""Message formatting with placeholders and plural forms (I18N-9, I18N-12).

Supports ``{name}`` placeholders and the ICU MessageFormat plural subset familiar to translators::

    {count, plural, one {# match} other {# matches}}

``#`` stands for the number. Categories follow the CLDR plural rules of the seed languages.
"""

from __future__ import annotations

from collections.abc import Mapping
import re

_PLURAL = re.compile(r"\{(\w+),\s*plural,\s*((?:\w+\s*\{[^{}]*\}\s*)+)\}")
_CASE = re.compile(r"(\w+)\s*\{([^{}]*)\}")
_SIMPLE = re.compile(r"\{(\w+)\}")


def plural_category(language: str, count: int) -> str:
    """Return the CLDR plural category for integers in the given language."""
    base = language.split("-", maxsplit=1)[0].lower()
    if base == "fr":
        return "one" if count in (0, 1) else "other"
    if base == "pl":
        if count == 1:
            return "one"
        if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
            return "few"
        return "many"
    return "one" if count == 1 else "other"  # en, de, es, it, nl, pt and fallback


def format_message(template: str, values: Mapping[str, str], language: str) -> str:
    """Fill placeholders and choose plural forms. Unknown placeholders stay as they are."""

    def plural(match: re.Match[str]) -> str:
        name, body = match.group(1), match.group(2)
        if name not in values:
            return match.group(0)
        raw = values[name]
        cases: dict[str, str] = dict(_CASE.findall(body))
        category = plural_category(language, int(raw)) if raw.isdigit() else "other"
        chosen = cases.get(category, cases.get("other", ""))
        return chosen.replace("#", raw)

    def simple(match: re.Match[str]) -> str:
        return values.get(match.group(1), match.group(0))

    return _SIMPLE.sub(simple, _PLURAL.sub(plural, template))
