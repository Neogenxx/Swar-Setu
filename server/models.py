"""Pydantic models for every request and response."""

from __future__ import annotations

import base64
import binascii
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Lang = Literal["hi", "te", "ta", "en"]
UserLang = Literal["hi", "te", "ta"]
FieldType = Literal["name", "date", "phone", "pin", "dropdown", "text"]

_AADHAAR_ID = re.compile(r"aadh?a+r|(^|_)uid", re.I)
_AADHAAR_LABEL = re.compile(
    r"aadh?a+r\s*(card\s*)?(number|no\b|num|#)|\buid\b|आधार\s*(कार्ड\s*)?(नंबर|संख्या)|ఆధార్\s*(నంబర్|సంఖ్య)|ஆதார்\s*(எண்|நம்பர்)",
    re.I,
)

# ~30 s of 16 kHz mono 16-bit WAV, base64-encoded. Turns are much shorter than this.
MAX_AUDIO_B64 = 1_400_000


class Option(BaseModel):
    value: str = Field(min_length=1, max_length=100)  # English value written into the form
    aliases: dict[str, list[str]] = {}  # spoken words per language that mean this option


class FieldSpec(BaseModel):
    """One voice field, as sent by the widget from the page's JSON config."""

    id: str = Field(pattern=r"^[A-Za-z0-9_\-]{1,64}$")
    type: FieldType
    label: str = Field(min_length=1, max_length=200)
    options: list[Option] = []

    @field_validator("options", mode="before")
    @classmethod
    def _strings_to_options(cls, v: object) -> object:
        if isinstance(v, list):
            return [{"value": o} if isinstance(o, str) else o for o in v]
        return v

    @model_validator(mode="after")
    def _check(self) -> FieldSpec:
        # Hard rule: the Aadhaar number is never a voice field. ("Name as in Aadhaar" is fine.)
        if _AADHAAR_ID.search(self.id) or _AADHAAR_LABEL.search(self.label):
            raise ValueError("the Aadhaar number is typed by the operator and can never be a voice field")
        if self.type == "dropdown" and not self.options:
            raise ValueError(f"dropdown field {self.id!r} needs options")
        return self


class Spoken(BaseModel):
    """Something the widget says: caption text plus base64 WAV (None if TTS failed)."""

    text: str
    audio: str | None = None


class AudioIn(BaseModel):
    """One spoken turn. audio=None means the widget heard no speech (counts as a failed attempt)."""

    audio: str | None = Field(
        default=None, min_length=16, max_length=MAX_AUDIO_B64, description="base64 WAV, 16 kHz mono 16-bit"
    )

    @field_validator("audio")
    @classmethod
    def _is_wav(cls, v: str | None) -> str | None:
        if v is None:
            return v
        try:
            head = base64.b64decode(v[:16], validate=True)
        except (binascii.Error, ValueError) as e:
            raise ValueError("audio must be base64") from e
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise ValueError("audio must be a WAV file")
        return v


class SessionCreate(BaseModel):
    fields: list[FieldSpec] = Field(min_length=1, max_length=30)
    region: UserLang = "hi"
    languages: list[UserLang] = ["hi", "te", "ta"]


class SessionCreated(BaseModel):
    session_id: str
    consent: Spoken


class DetectOut(BaseModel):
    language: UserLang | None
    confirm: Spoken | None = None


class LanguageIn(BaseModel):
    language: UserLang


class YesNoOut(BaseModel):
    answer: Literal["yes", "no"] | None
    transcript: str = ""


class AnswerOut(BaseModel):
    status: Literal["filled", "reask", "skip"]
    value: str | None = None
    transcript: str = ""  # caption only; never stored or logged
    speech: Spoken | None = None


class ReadbackIn(BaseModel):
    values: dict[str, str] = {}  # current form values, so operator edits are read back too


class ReadbackItem(BaseModel):
    field_id: str
    label: str
    value: str | None


class ReadbackOut(BaseModel):
    items: list[ReadbackItem]
    speech: list[Spoken]  # played in order: intro, one per answer, confirm question


class ReadbackAnswerOut(BaseModel):
    status: Literal["confirmed", "change", "unclear"]
    field_id: str | None = None
    transcript: str = ""
    speech: Spoken | None = None


class Ok(BaseModel):
    ok: bool = True
