"""Rule-based romanisation of Devanagari, Telugu and Tamil into plain English spelling.

Used for names when the speech provider has no transliteration API (the ElevenLabs stand-in),
and as a dropdown fallback. Bhashini transliteration is the better path when available.

The three Unicode blocks share one layout (ISCII heritage), so one offset table serves all.
Rough by design: 'रमेश कुमार' -> 'ramesh kumar', 'కృష్ణ' -> 'krishna', but Tamil has no voiced
letters, so 'முருகன்' -> 'murukan' (not 'Murugan'). The operator can correct by typing.
"""

from __future__ import annotations

import unicodedata

_BLOCKS = {"hi": 0x0900, "te": 0x0C00, "ta": 0x0B80}

_CONS = {
    0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "n", 0x1A: "ch", 0x1B: "chh", 0x1C: "j",
    0x1D: "jh", 0x1E: "n", 0x1F: "t", 0x20: "th", 0x21: "d", 0x22: "dh", 0x23: "n", 0x24: "t",
    0x25: "th", 0x26: "d", 0x27: "dh", 0x28: "n", 0x29: "n", 0x2A: "p", 0x2B: "ph", 0x2C: "b",
    0x2D: "bh", 0x2E: "m", 0x2F: "y", 0x30: "r", 0x31: "r", 0x32: "l", 0x33: "l", 0x34: "zh",
    0x35: "v", 0x36: "sh", 0x37: "sh", 0x38: "s", 0x39: "h",
}
_VOWELS = {
    0x05: "a", 0x06: "a", 0x07: "i", 0x08: "i", 0x09: "u", 0x0A: "u", 0x0B: "ri",
    0x0E: "e", 0x0F: "e", 0x10: "ai", 0x12: "o", 0x13: "o", 0x14: "au",
}
_SIGNS = {
    0x3E: "a", 0x3F: "i", 0x40: "i", 0x41: "u", 0x42: "u", 0x43: "ri",
    0x46: "e", 0x47: "e", 0x48: "ai", 0x4A: "o", 0x4B: "o", 0x4C: "au",
}
_NASAL = {0x01, 0x02}  # candrabindu, anusvara
_VISARGA, _NUKTA, _VIRAMA = 0x03, 0x3C, 0x4D
_NUKTA_FIX = {"j": "z", "ph": "f", "k": "q", "d": "r", "dh": "rh"}


def _word(word: str, base: int, schwa_delete: bool) -> str:
    parts: list[str] = []
    pending = False  # consonant still carrying its inherent 'a'
    after_virama = False  # the next consonant is part of a cluster
    final_in_cluster = False
    for ch in word:
        off = ord(ch) - base
        if not 0 <= off < 0x80:
            if pending:
                parts.append("a")
                pending = False
            if ch.isascii() and ch.isalpha():
                parts.append(ch.lower())
            continue
        if off in _CONS:
            if pending:
                parts.append("a")
            final_in_cluster = after_virama
            parts.append(_CONS[off])
            pending, after_virama = True, False
        elif off == _NUKTA and parts:
            parts[-1] = _NUKTA_FIX.get(parts[-1], parts[-1])
        elif off in _SIGNS:
            parts.append(_SIGNS[off])
            pending = False
        elif off == _VIRAMA:
            pending, after_virama = False, True
        else:
            if pending:
                parts.append("a")
                pending = False
            if off in _VOWELS:
                parts.append(_VOWELS[off])
            elif off in _NASAL:
                parts.append("n")
            elif off == _VISARGA:
                parts.append("h")
    # Hindi drops the final inherent vowel ('राम' -> 'ram'), except after a cluster ('कृष्ण' -> 'krishna').
    if pending and not (schwa_delete and not final_in_cluster and len(parts) > 1):
        parts.append("a")
    return "".join(parts)


def romanise(text: str, lang: str) -> str:
    base = _BLOCKS.get(lang)
    if base is None:
        return text
    words = (_word(w, base, lang == "hi") for w in unicodedata.normalize("NFC", text).split())
    return " ".join(w for w in words if w)
