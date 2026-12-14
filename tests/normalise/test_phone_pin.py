from __future__ import annotations

import pytest

from server.normalise import phone, pin
from server.normalise.numbers import spoken_digits, token_values


@pytest.mark.parametrize(
    ("transcript", "lang", "expected"),
    [
        ("नौ आठ सात छह पांच चार तीन दो एक शून्य", "hi", "9876543210"),
        ("मेरा नंबर 98765 43210 है", "hi", "9876543210"),
        ("९८७६५४३२१०", "hi", "9876543210"),
        ("+91 98765 43210", "en", "9876543210"),
        ("09876543210", "en", "9876543210"),
        ("nine eight seven six five double four three two one", "en", "9876544321"),
        ("nau aath saat chhe paanch char teen do ek shunya", "hi", "9876543210"),  # romanised Hindi
        ("नौ आठ seven six five four three two one zero", "hi", "9876543210"),  # mixed
        ("తొమ్మిది ఎనిమిది ఏడు ఆరు ఐదు నాలుగు మూడు రెండు ఒకటి సున్నా", "te", "9876543210"),
        ("ஒன்பது எட்டு ஏழு ஆறு ஐந்து நான்கு மூன்று இரண்டு ஒன்று பூஜ்ஜியம்", "ta", "9876543210"),
        ("98765 4321", "hi", None),  # 9 digits
        ("58765 43210", "hi", None),  # must start 6-9
        ("", "hi", None),
    ],
)
def test_phone(transcript: str, lang: str, expected: str | None) -> None:
    assert phone.normalise(transcript, lang) == expected


@pytest.mark.parametrize(
    ("transcript", "lang", "expected"),
    [
        ("पांच छह शून्य शून्य शून्य एक", "hi", "560001"),
        ("560 001", "en", "560001"),
        ("five six double zero zero one", "en", "560001"),
        ("ఐదు ఆరు సున్నా సున్నా సున్నా ఒకటి", "te", "560001"),
        ("ஆறு லட்சம்", "ta", None),
        ("056001", "en", None),
        ("56001", "en", None),
    ],
)
def test_pin(transcript: str, lang: str, expected: str | None) -> None:
    assert pin.normalise(transcript, lang) == expected


def test_spoken_digits_triple() -> None:
    assert spoken_digits("triple nine", "en") == "999"


def test_token_values_join_english_tens_and_scales() -> None:
    assert token_values("twenty five", "en") == [25]
    assert token_values("two thousand and five", "en") == [2005]
    assert token_values("उन्नीस सौ नब्बे", "hi") == []  # 90 not in the Hindi table yet: re-ask, never guess
