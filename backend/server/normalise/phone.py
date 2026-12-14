"""Mobile number: 10 digits starting 6-9. Accepts +91 / 0 prefixes."""

from __future__ import annotations

import re

from server.normalise.numbers import spoken_digits

_VALID = re.compile(r"[6-9]\d{9}")


def normalise(transcript: str, lang: str) -> str | None:
    digits = spoken_digits(transcript, lang)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if _VALID.fullmatch(digits) else None
