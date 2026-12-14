"""Shared text helpers for normalisers. Pure functions only."""

from __future__ import annotations

import re
import unicodedata

# Devanagari, Telugu and Tamil digits -> ASCII
_NATIVE_DIGITS = str.maketrans(
    "०१२३४५६७८९" "౦౧౨౩౪౫౬౭౮౯" "௦௧௨௩௪௫௬௭௮௯",
    "0123456789" * 3,
)
_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍﻿"))

# Split on whitespace and punctuation. Don't use \w: Indic vowel signs are not \w in Python.
_SPLIT = re.compile(r"[\s,.;:!?।॥\-/()\"'’‘“”]+")


def prep(text: str) -> str:
    """NFC, no zero-width joiners, native digits as ASCII, lower case, single spaces."""
    text = unicodedata.normalize("NFC", text).translate(_ZERO_WIDTH).translate(_NATIVE_DIGITS)
    return " ".join(text.lower().split())


def tokenize(text: str) -> list[str]:
    return [t for t in _SPLIT.split(prep(text)) if t]


def is_ascii_number(token: str) -> bool:
    return token.isascii() and token.isdigit()


def is_latin(text: str) -> bool:
    return all(c.isascii() for c in text)


def remove_phrases(tokens: list[str], phrases: list[str]) -> list[str]:
    """Remove every whole-word occurrence of each phrase, longest phrases first."""
    out = list(tokens)
    for phrase in sorted((tokenize(p) for p in phrases), key=len, reverse=True):
        n = len(phrase)
        if not n:
            continue
        i = 0
        while i <= len(out) - n:
            if out[i : i + n] == phrase:
                del out[i : i + n]
            else:
                i += 1
    return out
