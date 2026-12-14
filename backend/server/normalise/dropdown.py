"""Match a spoken answer to one dropdown option.

Order: exact keyword (option value or alias as whole words), then number rule ("12th"),
then rapidfuzz. Below the threshold -> None, and the caller re-asks.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from server.models import Option
from server.normalise.numbers import token_values
from server.normalise.text import tokenize

FUZZY_THRESHOLD = 80


def _choices(options: list[Option], lang: str, extra: dict[str, list[str]] | None) -> list[tuple[str, str]]:
    """(spoken form, option value) pairs for this language, English always included."""
    out: list[tuple[str, str]] = []
    for o in options:
        words = [o.value, *o.aliases.get(lang, []), *o.aliases.get("en", []), *(extra or {}).get(o.value, [])]
        out.extend((_words(w), o.value) for w in words if _words(w))
    return out


def _words(text: str) -> str:
    return " ".join(tokenize(text))


def match(
    transcript: str,
    lang: str,
    options: list[Option],
    extra_aliases: dict[str, list[str]] | None = None,
    threshold: int = FUZZY_THRESHOLD,
) -> str | None:
    text = _words(transcript)
    if not text:
        return None
    choices = _choices(options, lang, extra_aliases)
    padded = f" {text} "

    # 1. keyword: exactly one option named in the answer
    found = [(s, v) for s, v in choices if f" {s} " in padded]
    # longest match wins: "post graduate" beats "graduate"
    hits = {v for s, v in found if not any(s != s2 and f" {s} " in f" {s2} " for s2, _ in found)}
    if len(hits) == 1:
        return hits.pop()
    if len(hits) > 1:
        return None  # "not male, female": ambiguous, re-ask

    # 2. number rule: "बारहवीं" is TODO; "12th" / "12" picks the option that mentions 12
    numbers = [int(d) for d in re.findall(r"\d+", text)] + token_values(text, lang)
    for n in dict.fromkeys(numbers):
        found = {o.value for o in options if re.search(rf"\b{n}(st|nd|rd|th)?\b", o.value, re.I)}
        if len(found) == 1:
            return found.pop()

    # 3. fuzzy
    best = process.extractOne(text, [c[0] for c in choices], scorer=fuzz.WRatio, score_cutoff=threshold)
    return choices[best[2]][1] if best else None
