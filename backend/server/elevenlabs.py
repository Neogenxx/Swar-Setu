"""ElevenLabs as a STAND-IN for Bhashini, until Bhashini keys arrive.

Same interface as BhashiniClient (server.bhashini.SpeechClient):
- ASR and language detection: Scribe, POST /v1/speech-to-text (multipart, `file`, `model_id`,
  optional `language_code`; omitted -> language detected, returned in `language_code`).
- TTS: POST /v1/text-to-speech/{voice_id}?output_format=wav_16000 -> WAV bytes.
- Transliteration: no ElevenLabs API, so our rule-based romaniser (Indic -> English only).
- Translation: no ElevenLabs API, so text comes back unchanged (callers fall back to
  hand-written aliases and English labels).

Docs: https://elevenlabs.io/docs/api-reference/speech-to-text/convert
      https://elevenlabs.io/docs/api-reference/text-to-speech/convert
Audio goes to a third-party service outside India: dummy data only, and never Aadhaar.
Any accuracy number measured with this provider must say so (it is not a Bhashini result).
"""

from __future__ import annotations

import base64
import logging
from typing import Any

import httpx

from server.bhashini.client import BhashiniError, send_with_retry
from server.config import Settings
from server.normalise.romanise import romanise

log = logging.getLogger(__name__)

# The docs show both ISO 639-1 ("en") and ISO 639-3 ("eng") for language_code; accept both.
_LANG = {"hi": "hi", "hin": "hi", "te": "te", "tel": "te", "ta": "ta", "tam": "ta", "en": "en", "eng": "en"}


class ElevenLabsClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._s = settings
        self._http = httpx.AsyncClient(
            base_url=settings.elevenlabs_base_url,
            timeout=settings.http_timeout_s,
            headers={"xi-api-key": settings.elevenlabs_api_key},
            transport=transport,
        )
        self._warned_translate = False

    @property
    def cache_tag(self) -> str | None:
        return f"elevenlabs/{self._s.elevenlabs_tts_model}/{self._s.elevenlabs_voice_id}"

    async def _stt(self, wav_b64: str, lang: str | None) -> dict[str, Any]:
        data = {"model_id": self._s.elevenlabs_stt_model}
        if lang:
            data["language_code"] = lang
        files = {"file": ("turn.wav", base64.b64decode(wav_b64), "audio/wav")}
        r = await send_with_retry(self._http, "/v1/speech-to-text", data=data, files=files)
        try:
            return r.json()
        except ValueError as e:
            raise BhashiniError("response is not JSON") from e

    async def asr(self, wav_b64: str, lang: str) -> str:
        return str((await self._stt(wav_b64, lang)).get("text") or "")

    async def detect_language(self, wav_b64: str) -> str | None:
        res = await self._stt(wav_b64, None)
        code = str(res.get("language_code") or "").lower()
        log.info("language detected: %s (p=%s)", code, res.get("language_probability"))
        return _LANG.get(code)

    async def tts(self, text: str, lang: str) -> str:
        body: dict[str, Any] = {"text": text, "model_id": self._s.elevenlabs_tts_model}
        if not self._s.elevenlabs_tts_model.startswith("eleven_multilingual"):
            body["language_code"] = lang  # not supported by multilingual_v2
        r = await send_with_retry(
            self._http,
            f"/v1/text-to-speech/{self._s.elevenlabs_voice_id}",
            params={"output_format": "wav_16000"},
            json=body,
            timeout=self._s.elevenlabs_tts_timeout_s,
        )
        return base64.b64encode(r.content).decode()

    async def transliterate(self, text: str, src: str, tgt: str = "en") -> str:
        return romanise(text, src) if tgt == "en" else text

    async def translate(self, text: str, src: str, tgt: str) -> str:
        if not self._warned_translate:
            log.warning("translation is not available with the ElevenLabs stand-in; using text as is")
            self._warned_translate = True
        return text

    async def aclose(self) -> None:
        await self._http.aclose()
