"""Spoken numbers in Hindi, Telugu, Tamil and English. Pure functions only.

Speakers mix languages ("nau aath double five"), so every lookup falls back to the
other languages' tables after the chosen one.

TODO(10 Dec):
- Hindi 32-99 (irregular: "बत्तीस", "नब्बे" ...) and "सौ"/"हज़ार" for spoken years ("उन्नीस सौ नब्बे").
- Telugu and Tamil 10-99 (compound forms: "ఇరవై ఐదు", "இருபத்தைந்து").
- Romanised Hindi beyond 0-9 ("pachees").
- English pairs in phone numbers ("ninety eight seventy six").
"""

from __future__ import annotations

from server.normalise.text import is_ascii_number, prep, tokenize


def _table(*groups: tuple[int, str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for value, words in groups:
        for w in words.split():
            out[prep(w)] = value
    return out


WORDS: dict[str, dict[str, int]] = {
    "en": _table(
        (0, "zero oh nil"), (1, "one"), (2, "two"), (3, "three"), (4, "four"), (5, "five"),
        (6, "six"), (7, "seven"), (8, "eight"), (9, "nine"), (10, "ten"), (11, "eleven"),
        (12, "twelve"), (13, "thirteen"), (14, "fourteen"), (15, "fifteen"), (16, "sixteen"),
        (17, "seventeen"), (18, "eighteen"), (19, "nineteen"), (20, "twenty"), (30, "thirty"),
        (40, "forty"), (50, "fifty"), (60, "sixty"), (70, "seventy"), (80, "eighty"), (90, "ninety"),
        # romanised Hindi, as some speakers or ASR output it
        (0, "shunya"), (1, "ek"), (2, "do"), (3, "teen"), (4, "char chaar"), (5, "panch paanch"),
        (6, "chhe chheh"), (7, "saat"), (8, "aath"), (9, "nau"),
    ),
    "hi": _table(
        (0, "शून्य ज़ीरो जीरो"), (1, "एक वन"), (2, "दो टू"), (3, "तीन थ्री"), (4, "चार फोर"),
        (5, "पांच पाँच फाइव"), (6, "छह छः छे सिक्स"), (7, "सात सेवन"), (8, "आठ"), (9, "नौ नाइन"),
        (10, "दस"), (11, "ग्यारह"), (12, "बारह"), (13, "तेरह"), (14, "चौदह"), (15, "पंद्रह पन्द्रह"),
        (16, "सोलह"), (17, "सत्रह"), (18, "अठारह"), (19, "उन्नीस"), (20, "बीस"), (21, "इक्कीस"),
        (22, "बाईस"), (23, "तेईस"), (24, "चौबीस"), (25, "पच्चीस"), (26, "छब्बीस"), (27, "सत्ताईस"),
        (28, "अट्ठाईस अठाईस"), (29, "उनतीस उन्तीस"), (30, "तीस"), (31, "इकतीस इकत्तीस"),
    ),
    "te": _table(
        (0, "సున్నా జీరో"), (1, "ఒకటి ఒక"), (2, "రెండు"), (3, "మూడు"), (4, "నాలుగు"),
        (5, "ఐదు అయిదు"), (6, "ఆరు"), (7, "ఏడు"), (8, "ఎనిమిది"), (9, "తొమ్మిది"), (10, "పది"),
    ),
    "ta": _table(
        (0, "பூஜ்ஜியம் பூஜ்யம் சைபர் ஜீரோ"), (1, "ஒன்று ஒண்ணு"), (2, "இரண்டு ரெண்டு"),
        (3, "மூன்று மூணு"), (4, "நான்கு நாலு"), (5, "ஐந்து அஞ்சு"), (6, "ஆறு"), (7, "ஏழு"),
        (8, "எட்டு"), (9, "ஒன்பது"), (10, "பத்து"),
    ),
}

REPEAT = _table((2, "double डबल డబుల్ டபுள்"), (3, "triple ट्रिपल ట్రిపుల్ ட்ரிபிள்"))
SCALE = _table((100, "hundred सौ వంద వందల நூறு"), (1000, "thousand हज़ार हजार వెయ్యి వేల ஆயிரம்"))
_AND = {prep(w) for w in "and और మరియు மற்றும்".split()}


def word_value(token: str, lang: str) -> int | None:
    """Value of one number word, trying `lang` first, then the other languages."""
    token = prep(token)
    for code in (lang, *(c for c in WORDS if c != lang)):
        if token in WORDS.get(code, {}):
            return WORDS[code][token]
    return None


def token_values(text: str, lang: str) -> list[int]:
    """Every number in the text, in order: '15 अगस्त 1990' -> [15, 1990].

    Joins "twenty five" -> 25 and "two thousand five" / "उन्नीस सौ ..." -> scaled values.
    Returns [] if a word after "सौ"/"hundred" is not a known number, so callers re-ask
    instead of guessing (e.g. "उन्नीस सौ नब्बे" until 90 is in the Hindi table).
    """
    out: list[int] = []
    after_scale = False
    for tok in tokenize(text):
        if tok in _AND:
            continue
        if tok in SCALE:
            if out:
                out[-1] *= SCALE[tok]
            else:
                out.append(SCALE[tok])
            after_scale = True
            continue
        v = int(tok) if is_ascii_number(tok) else word_value(tok, lang)
        if v is None:
            if after_scale:
                return []
            continue
        if after_scale and v < 100:
            out[-1] += v
        elif out and out[-1] in range(20, 100, 10) and 1 <= v <= 9 and not is_ascii_number(tok):
            out[-1] += v  # "twenty five" -> 25
        else:
            out.append(v)
        after_scale = False
    return out


def spoken_digits(text: str, lang: str) -> str:
    """Digit string from speech: 'नौ आठ double five 4321' -> '98554321'. Unknown words are skipped."""
    out: list[str] = []
    repeat = 1
    for tok in tokenize(text):
        if tok in REPEAT:
            repeat = REPEAT[tok]
            continue
        if is_ascii_number(tok):
            chunk = tok
        else:
            v = word_value(tok, lang)
            if v is None or v > 99:
                continue
            chunk = str(v)
        out.append(chunk[0] * repeat + chunk[1:])
        repeat = 1
    return "".join(out)
