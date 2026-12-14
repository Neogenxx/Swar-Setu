from __future__ import annotations

import datetime as dt

import pytest

from server.normalise import date

TODAY = dt.date(2026, 12, 14)


@pytest.mark.parametrize(
    ("transcript", "lang", "expected"),
    [
        ("15/08/1990", "hi", "15-08-1990"),
        ("15 8 90", "hi", "15-08-1990"),
        ("पंद्रह अगस्त 1990", "hi", "15-08-1990"),
        ("मेरा जन्म पच्चीस फ़रवरी 1985 को हुआ", "hi", "25-02-1985"),
        ("twenty five december nineteen ninety", "en", "25-12-1990"),
        ("ten march two thousand five", "en", "10-03-2005"),
        ("5 ఆగస్టు 1985", "te", "05-08-1985"),
        ("12 ஜனவரி 2001", "ta", "12-01-2001"),
        ("31 फरवरी 1990", "hi", None),  # no such date
        ("1 1 2030", "hi", None),  # future
        ("अगस्त", "hi", None),
    ],
)
def test_date(transcript: str, lang: str, expected: str | None) -> None:
    assert date.normalise(transcript, lang, today=TODAY) == expected


def test_hindi_spoken_years_reask_until_supported() -> None:
    # TODO(normalisers): Hindi 32-99 so "उन्नीस सौ नब्बे" -> 1990. Until then: None (re-ask), never a wrong year.
    assert date.normalise("पच्चीस जनवरी उन्नीस सौ नब्बे", "hi", today=TODAY) is None
