"""Turn a transcript into a field value. Shared by the API and the benchmark."""

from __future__ import annotations

import asyncio
import logging

from rapidfuzz import fuzz, process

from server.bhashini import BhashiniError, SpeechClient
from server.models import FieldSpec
from server.normalise import date, dropdown, name, phone, pin
from server.normalise.romanise import romanise
from server.normalise.text import is_latin, tokenize
from server.prompts import NO_WORDS, YES_WORDS
from server.session import Session

log = logging.getLogger(__name__)


async def interpret(
    client: SpeechClient,
    f: FieldSpec,
    transcript: str,
    lang: str,
    extra_aliases: dict[str, list[str]] | None = None,
) -> str | None:
    """Valid English value for the field, or None to re-ask."""
    if f.type == "phone":
        return phone.normalise(transcript, lang)
    if f.type == "pin":
        return pin.normalise(transcript, lang)
    if f.type == "date":
        return date.normalise(transcript, lang)
    if f.type == "dropdown":
        value = dropdown.match(transcript, lang, f.options, extra_aliases)
        if value is None and lang != "en":
            # fallback: romanised speech against the English options ("गुजरात" -> "gujarat"), stricter threshold
            value = dropdown.match(romanise(transcript, lang), "en", f.options, threshold=90)
        return value
    # name / text: strip fillers in the native script, then transliterate to English
    core = name.strip_fillers(transcript, lang)
    if not core:
        return None
    english = core if is_latin(core) else await client.transliterate(core, lang, "en")
    return name.clean(english)


def yes_no(transcript: str, lang: str) -> str | None:
    words = set(tokenize(transcript))
    no = words & set(tokenize(" ".join(NO_WORDS.get(lang, []) + NO_WORDS["en"])))
    yes = words & set(tokenize(" ".join(YES_WORDS.get(lang, []) + YES_WORDS["en"])))
    if no and not yes:
        return "no"
    if yes and not no:
        return "yes"
    return None


def which_field(transcript: str, labels: dict[str, str], threshold: int = 75) -> str | None:
    """Field id the user named during read-back ("change the mobile number"), by fuzzy label match."""
    text = " ".join(tokenize(transcript))
    if not text or not labels:
        return None
    ids = list(labels)
    best = process.extractOne(text, [labels[i] for i in ids], scorer=fuzz.partial_ratio, score_cutoff=threshold)
    return ids[best[2]] if best else None


async def speakable(client: SpeechClient, session: Session, f: FieldSpec, value: str) -> str:
    """How an English form value is read aloud in the user's language.

    Phone/PIN digit by digit; dropdowns as their alias in the language; names transliterated
    back into the native script, since Indic TTS reads Latin text poorly.
    TODO(11 Dec): dates as spoken words ("15 अगस्त 1990"), and letter-by-letter English spelling on request.
    """
    lang = session.lang
    if f.type in ("phone", "pin"):
        return " ".join(value)
    if f.type == "dropdown":
        for o in f.options:
            if o.value == value:
                spoken = o.aliases.get(lang) or session.option_aliases.get(value)
                return spoken[0] if spoken else value
        return value
    if f.type in ("name", "text") and lang != "en":
        try:
            return await client.transliterate(value, "en", lang)
        except BhashiniError:
            return value
    return value


async def prepare_language(session: Session, client: SpeechClient) -> None:
    """Translate dropdown options that have no hand-written aliases into the chosen language, once."""
    lang = session.lang
    if lang == "en":
        return
    todo = [
        o.value
        for f in session.fields.values()
        if f.type == "dropdown"
        for o in f.options
        if not o.aliases.get(lang) and o.value not in session.option_aliases
    ]

    sem = asyncio.Semaphore(6)

    async def one(value: str) -> None:
        async with sem:
            try:
                session.option_aliases[value] = [await client.translate(value, "en", lang)]
            except BhashiniError as e:
                log.warning("option translation failed (%s): %s", lang, e)

    await asyncio.gather(*(one(v) for v in dict.fromkeys(todo)))
