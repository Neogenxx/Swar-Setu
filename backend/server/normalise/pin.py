"""PIN code: 6 digits, first digit 1-9."""

from __future__ import annotations

import re

from server.normalise.numbers import spoken_digits

_VALID = re.compile(r"[1-9]\d{5}")


def normalise(transcript: str, lang: str) -> str | None:
    digits = spoken_digits(transcript, lang)
    return digits if _VALID.fullmatch(digits) else None
