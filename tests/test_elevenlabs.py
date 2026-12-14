"""ElevenLabs stand-in: request shape and response parsing, with httpx.MockTransport (no network)."""

from __future__ import annotations

import asyncio
import base64
import json

import httpx

from server.config import Settings
from server.elevenlabs import ElevenLabsClient

S = Settings(
    _env_file=None, speech_provider="elevenlabs", elevenlabs_api_key="key", elevenlabs_voice_id="voice123"
)
WAV = base64.b64encode(b"RIFF\x00\x00\x00\x00WAVEfmt ").decode()


def client(handler) -> ElevenLabsClient:  # type: ignore[no-untyped-def]
    return ElevenLabsClient(S, transport=httpx.MockTransport(handler))


def test_asr_sends_language_and_detect_does_not() -> None:
    bodies: list[bytes] = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/speech-to-text"
        assert req.headers["xi-api-key"] == "key"
        bodies.append(req.content)
        return httpx.Response(200, json={"text": "नमस्ते", "language_code": "hin", "language_probability": 0.9})

    async def go() -> tuple[str, str | None]:
        c = client(handler)
        return await c.asr(WAV, "hi"), await c.detect_language(WAV)

    assert asyncio.run(go()) == ("नमस्ते", "hi")  # ISO 639-3 'hin' mapped to 'hi'
    assert b'name="model_id"' in bodies[0] and b"scribe_v2" in bodies[0]
    assert b'name="language_code"' in bodies[0]
    assert b'name="language_code"' not in bodies[1]


def test_detect_maps_unknown_language_to_none() -> None:
    c = client(lambda req: httpx.Response(200, json={"text": "", "language_code": "fr"}))
    assert asyncio.run(c.detect_language(WAV)) is None


def test_tts_asks_for_16k_wav() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/text-to-speech/voice123"
        assert req.url.params["output_format"] == "wav_16000"
        assert json.loads(req.content) == {"text": "నమస్కారం", "model_id": "eleven_v3", "language_code": "te"}
        return httpx.Response(200, content=b"RIFFxxxxWAVE")

    audio = asyncio.run(client(handler).tts("నమస్కారం", "te"))
    assert base64.b64decode(audio) == b"RIFFxxxxWAVE"


def test_transliteration_is_local() -> None:
    c = client(lambda req: httpx.Response(500))
    assert asyncio.run(c.transliterate("రాము", "te")) == "ramu"
    assert asyncio.run(c.translate("Goa", "en", "hi")) == "Goa"
