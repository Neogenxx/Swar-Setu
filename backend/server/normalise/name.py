"""Names (and other free text like district): strip spoken fillers, then clean the English spelling.

Transliteration to English happens between the two steps (Bhashini call, in server/interpret.py),
so both functions here stay pure.
"""

from __future__ import annotations

import re

from server.normalise.text import remove_phrases, tokenize

FILLERS: dict[str, list[str]] = {
    "hi": ["मेरा पूरा नाम", "मेरा नाम", "पूरा नाम", "नाम", "है", "हैं", "जी", "मैं", "हूँ", "हूं"],
    "te": ["నా పూర్తి పేరు", "నా పేరు", "పూర్తి పేరు", "పేరు", "అండి", "నేను"],
    "ta": ["என் முழுப் பெயர்", "என்னுடைய பெயர்", "என் பெயர்", "முழுப் பெயர்", "பெயர்", "நான்", "ஆகும்"],
    "en": ["my full name is", "my name is", "my name", "name is", "i am", "this is", "it is"],
}

_KEEP = re.compile(r"[^A-Za-z .'\-]")


def strip_fillers(transcript: str, lang: str) -> str:
    """'मेरा नाम रमेश कुमार है' -> 'रमेश कुमार'."""
    tokens = remove_phrases(tokenize(transcript), FILLERS.get(lang, []) + FILLERS["en"])
    return " ".join(tokens)


def clean(english: str) -> str | None:
    """'  ramesh   KUMAR ' -> 'Ramesh Kumar'. None if nothing name-like is left."""
    text = " ".join(_KEEP.sub(" ", english).split())
    if sum(c.isalpha() for c in text) < 2:
        return None
    return " ".join(w[:1].upper() + w[1:].lower() for w in text.split())
