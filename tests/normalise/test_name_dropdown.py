from __future__ import annotations

import asyncio

import pytest

from server.bhashini.client import MockBhashiniClient
from server.fields import MOCK_BY_ID
from server.interpret import interpret
from server.normalise import dropdown, name
from server.normalise.romanise import romanise


@pytest.mark.parametrize(
    ("transcript", "lang", "expected"),
    [
        ("मेरा नाम रमेश कुमार है", "hi", "रमेश कुमार"),
        ("నా పేరు రాము", "te", "రాము"),
        ("என் பெயர் முருகன்", "ta", "முருகன்"),
        ("my name is Ramesh Kumar", "en", "ramesh kumar"),
    ],
)
def test_strip_fillers(transcript: str, lang: str, expected: str) -> None:
    assert name.strip_fillers(transcript, lang) == expected


def test_clean() -> None:
    assert name.clean("  ramesh   KUMAR ") == "Ramesh Kumar"
    assert name.clean("रमेश") is None
    assert name.clean("9") is None


@pytest.mark.parametrize(
    ("text", "lang", "expected"),
    [
        ("रमेश कुमार", "hi", "ramesh kumar"),
        ("कृष्ण", "hi", "krishna"),
        ("सीता", "hi", "sita"),
        ("ज़ाकिर", "hi", "zakir"),
        ("రాము", "te", "ramu"),
        ("లక్ష్మి", "te", "lakshmi"),
        ("முருகன்", "ta", "murukan"),  # Tamil script has no voiced letters: rough by design
        ("Ramesh", "hi", "ramesh"),
    ],
)
def test_romanise(text: str, lang: str, expected: str) -> None:
    assert romanise(text, lang) == expected


def test_name_end_to_end_with_mock_provider() -> None:
    f = MOCK_BY_ID["full_name"]
    got = asyncio.run(interpret(MockBhashiniClient(), f, "मेरा नाम रमेश कुमार है", "hi"))
    assert got == "Ramesh Kumar"


GENDER = MOCK_BY_ID["gender"].options
EDUCATION = MOCK_BY_ID["education"].options


@pytest.mark.parametrize(
    ("transcript", "lang", "options", "expected"),
    [
        ("मैं पुरुष हूँ", "hi", GENDER, "Male"),
        ("ஆண்", "ta", GENDER, "Male"),
        ("ఆడ", "te", GENDER, "Female"),
        ("female", "hi", GENDER, "Female"),
        ("पुरुष नहीं महिला", "hi", GENDER, None),  # two options named: re-ask
        ("पता नहीं", "hi", GENDER, None),
        ("मैंने बारहवीं तक पढ़ाई की", "hi", EDUCATION, "12th pass"),
        ("12th", "en", EDUCATION, "12th pass"),
        ("post graduate", "en", EDUCATION, "Post graduate"),  # longest match beats "graduate"
    ],
)
def test_dropdown(transcript: str, lang: str, options: list, expected: str | None) -> None:
    assert dropdown.match(transcript, lang, options) == expected


def test_dropdown_uses_session_translations() -> None:
    opts = MOCK_BY_ID["state"].options
    assert dropdown.match("गोवा", "hi", opts, extra_aliases={"Goa": ["गोवा"]}) == "Goa"


def test_state_falls_back_to_romanised_match() -> None:
    f = MOCK_BY_ID["state"]
    assert asyncio.run(interpret(MockBhashiniClient(), f, "गुजरात", "hi")) == "Gujarat"
