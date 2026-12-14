"""Date of birth -> DD-MM-YYYY. Day is assumed to come before month (Indian order)."""

from __future__ import annotations

import datetime as dt
import re

from server.normalise.numbers import token_values
from server.normalise.text import prep, tokenize

_NUMERIC = re.compile(r"\b(\d{1,2})\s*[/.\- ]\s*(\d{1,2})\s*[/.\- ]\s*(\d{2}|\d{4})\b")

_MONTH_NAMES = {
    1: "january jan जनवरी జనవరి ஜனவரி",
    2: "february feb फरवरी फ़रवरी ఫిబ్రవరి பிப்ரவரி",
    3: "march mar मार्च మార్చి மார்ச்",
    4: "april apr अप्रैल ఏప్రిల్ ஏப்ரல்",
    5: "may मई మే மே",
    6: "june jun जून జూన్ ஜூன்",
    7: "july jul जुलाई జూలై జులై ஜூலை",
    8: "august aug अगस्त ఆగస్టు ఆగస్ట్ ஆகஸ்ட்",
    9: "september sep sept सितंबर सितम्बर సెప్టెంబర్ செப்டம்பர்",
    10: "october oct अक्टूबर अक्तूबर అక్టోబర్ அக்டோபர்",
    11: "november nov नवंबर नवम्बर నవంబర్ நவம்பர்",
    12: "december dec दिसंबर दिसम्बर డిసెంబర్ டிசம்பர்",
}
# longest first, so "june" is tried before "jun"
_MONTHS = sorted(((prep(w), m) for m, ws in _MONTH_NAMES.items() for w in ws.split()), key=lambda x: -len(x[0]))


def _month(token: str) -> int | None:
    for name, m in _MONTHS:
        # Telugu and Tamil add case endings, so allow a suffix on longer names.
        if token == name or (len(name) >= 4 and token.startswith(name)):
            return m
    return None


def _year(rest: list[int], today: dt.date) -> int | None:
    if len(rest) == 1:
        y = rest[0]
        if y >= 1000:
            return y
        if y < 100:
            return 1900 + y if y > today.year % 100 else 2000 + y
    if len(rest) == 2 and rest[0] in (19, 20) and rest[1] < 100:  # "nineteen ninety"
        return rest[0] * 100 + rest[1]
    return None


def normalise(transcript: str, lang: str, today: dt.date | None = None) -> str | None:
    today = today or dt.date.today()
    text = prep(transcript)

    m = _NUMERIC.search(text)
    if m:
        nums, month = [int(g) for g in m.groups()], None
    else:
        month = None
        rest_tokens = []
        for tok in tokenize(text):
            found = _month(tok) if month is None else None
            if found:
                month = found
            else:
                rest_tokens.append(tok)
        nums = token_values(" ".join(rest_tokens), lang)

    if month is None:
        if len(nums) < 3:
            return None
        day, month, rest = nums[0], nums[1], nums[2:]
    else:
        if not nums:
            return None
        day, rest = nums[0], nums[1:]

    year = _year(rest, today)
    if year is None:
        return None
    try:
        d = dt.date(year, month, day)
    except ValueError:
        return None
    if not (1900 <= d.year and d <= today):
        return None
    return d.strftime("%d-%m-%Y")
