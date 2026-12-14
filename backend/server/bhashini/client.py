"""Bhashini client: one config call per (task, language), cached, then compute calls.

Docs: https://bhashini.gitbook.io/bhashini-apis/
Never log audio, transcripts or field values here: only task names, languages and error types.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import wave
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

from server.config import Settings

log = logging.getLogger(__name__)
FIXTURES = Path(__file__).parent / "fixtures"


class BhashiniError(Exception):
    """The speech provider (Bhashini, or a stand-in) was unreachable or sent back something we can't use."""


def error_detail(r: httpx.Response) -> str:
    """The provider's own error code and message, e.g. ElevenLabs {"detail": {"status", "message"}}.

    Error bodies carry codes and messages, not audio or transcripts; still capped at 200 chars.
    """
    try:
        body = r.json()
    except ValueError:
        return r.text[:200]
    detail = body.get("detail", body) if isinstance(body, dict) else body
    if isinstance(detail, dict):
        code = detail.get("status") or detail.get("code") or ""
        return f"{code}: {str(detail.get('message', ''))[:200]}".strip(": ")
    return str(detail)[:200]


def _retry_wait(r: httpx.Response | None) -> float:
    """Seconds to wait before the retry: the server's Retry-After if given (max 10 s)."""
    if r is not None:
        try:
            return min(float(r.headers.get("retry-after", "")), 10.0)
        except ValueError:
            pass
        if r.status_code == 429:
            return 2.0
    return 0.5


async def send_with_retry(http: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
    """POST with one retry on network errors, 5xx and 429 (rate limit). Other 4xx are not retried."""
    last = ""
    for attempt in (1, 2):
        r: httpx.Response | None = None
        try:
            r = await http.post(url, **kwargs)
        except httpx.TransportError as e:
            last = type(e).__name__
        else:
            if r.status_code < 400:
                return r
            last = f"HTTP {r.status_code} {error_detail(r)}".strip()
            if r.status_code < 500 and r.status_code != 429:
                raise BhashiniError(last)
        log.warning("speech API call failed (attempt %d): %s", attempt, last)
        if attempt == 1:
            await asyncio.sleep(_retry_wait(r))
    raise BhashiniError(last)


@dataclass(frozen=True)
class Service:
    callback_url: str
    inference_key: str
    service_id: str


class SpeechClient(Protocol):
    @property
    def cache_tag(self) -> str | None:
        """Identifies the voice (provider, model, voice) for saved prompt audio; None = don't save."""
        ...

    async def detect_language(self, wav_b64: str) -> str | None: ...
    async def asr(self, wav_b64: str, lang: str) -> str: ...
    async def tts(self, text: str, lang: str) -> str: ...
    async def transliterate(self, text: str, src: str, tgt: str = "en") -> str: ...
    async def translate(self, text: str, src: str, tgt: str) -> str: ...
    async def aclose(self) -> None: ...


# ---------------------------------------------------------------- response parsing


def _pick(data: Any, *path: str | int) -> Any:
    cur = data
    try:
        for p in path:
            cur = cur[p]
    except (KeyError, IndexError, TypeError) as e:
        raise BhashiniError(f"unexpected response shape at {path!r}") from e
    return cur


def parse_config_response(data: dict[str, Any], task: str) -> Service:
    endpoint = _pick(data, "pipelineInferenceAPIEndPoint")
    for cfg in _pick(data, "pipelineResponseConfig"):
        if cfg.get("taskType") == task:
            return Service(
                callback_url=_pick(endpoint, "callbackUrl"),
                inference_key=_pick(endpoint, "inferenceApiKey", "value"),
                service_id=_pick(cfg, "config", 0, "serviceId"),
            )
    raise BhashiniError(f"config response has no {task!r} service")


def find_lang_code(obj: Any) -> str | None:
    """Find the detected language code anywhere in a lang-detection response.

    TODO(10 Dec): once the raw response is logged, replace this with the exact path.
    """
    if isinstance(obj, dict):
        for key in ("langCode", "lang_code", "language", "sourceLanguage"):
            v = obj.get(key)
            if isinstance(v, str) and 2 <= len(v) <= 3:
                return v.lower()
        obj = list(obj.values())
    if isinstance(obj, list):
        for item in obj:
            found = find_lang_code(item)
            if found:
                return found
    return None


def _first_target(data: dict[str, Any]) -> str:
    target = _pick(data, "pipelineResponse", 0, "output", 0, "target")
    if isinstance(target, list):  # transliteration may return candidates
        target = target[0] if target else ""
    return str(target)


# ---------------------------------------------------------------- live client


class BhashiniClient:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._s = settings
        self._http = http or httpx.AsyncClient(timeout=settings.http_timeout_s)
        self._services: dict[tuple[str, str, str | None], Service] = {}
        self._lock = asyncio.Lock()
        self._logged_lang_detect = False

    @property
    def cache_tag(self) -> str | None:
        return f"bhashini/{self._s.tts_gender}"

    async def _post(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        r = await send_with_retry(self._http, url, headers=headers, json=body)
        try:
            return r.json()
        except ValueError as e:
            raise BhashiniError("response is not JSON") from e

    async def service(self, task: str, src: str, tgt: str | None = None) -> Service:
        key = (task, src, tgt)
        if key in self._services:
            return self._services[key]
        async with self._lock:
            if key not in self._services:
                language = {"sourceLanguage": src} | ({"targetLanguage": tgt} if tgt else {})
                body = {
                    "pipelineTasks": [{"taskType": task, "config": {"language": language}}],
                    "pipelineRequestConfig": {"pipelineId": self._s.bhashini_pipeline_id},
                }
                headers = {"userID": self._s.bhashini_user_id, "ulcaApiKey": self._s.bhashini_ulca_api_key}
                data = await self._post(self._s.bhashini_config_url, headers, body)
                self._services[key] = parse_config_response(data, task)
                log.info("Bhashini config cached: %s %s->%s", task, src, tgt)
        return self._services[key]

    async def _compute(
        self, svc: Service, task: str, config: dict[str, Any], input_data: dict[str, Any]
    ) -> dict[str, Any]:
        body = {
            "pipelineTasks": [{"taskType": task, "config": {**config, "serviceId": svc.service_id}}],
            "inputData": input_data,
        }
        return await self._post(svc.callback_url, {"Authorization": svc.inference_key}, body)

    async def asr(self, wav_b64: str, lang: str) -> str:
        svc = await self.service("asr", lang)
        data = await self._compute(
            svc,
            "asr",
            {"language": {"sourceLanguage": lang}, "audioFormat": "wav", "samplingRate": 16000},
            {"audio": [{"audioContent": wav_b64}]},
        )
        return str(_pick(data, "pipelineResponse", 0, "output", 0, "source"))

    async def tts(self, text: str, lang: str) -> str:
        svc = await self.service("tts", lang)
        data = await self._compute(
            svc,
            "tts",
            {"language": {"sourceLanguage": lang}, "gender": self._s.tts_gender},
            {"input": [{"source": text}]},
        )
        return str(_pick(data, "pipelineResponse", 0, "audio", 0, "audioContent"))

    async def detect_language(self, wav_b64: str) -> str | None:
        # The detection model lives on the same inference endpoint; reuse the ASR endpoint and key.
        base = await self.service("asr", "hi")
        svc = Service(base.callback_url, base.inference_key, self._s.lang_detect_service_id)
        data = await self._compute(svc, "audio-lang-detection", {}, {"audio": [{"audioContent": wav_b64}]})
        if not self._logged_lang_detect:  # contains language scores only, no user data
            log.info("lang-detection raw response (logged once): %s", json.dumps(data)[:2000])
            self._logged_lang_detect = True
        return find_lang_code(_pick(data, "pipelineResponse"))

    async def transliterate(self, text: str, src: str, tgt: str = "en") -> str:
        svc = await self.service("transliteration", src, tgt)
        data = await self._compute(
            svc,
            "transliteration",
            {"language": {"sourceLanguage": src, "targetLanguage": tgt}, "isSentence": True},
            {"input": [{"source": text}]},
        )
        return _first_target(data)

    async def translate(self, text: str, src: str, tgt: str) -> str:
        svc = await self.service("translation", src, tgt)
        data = await self._compute(
            svc,
            "translation",
            {"language": {"sourceLanguage": src, "targetLanguage": tgt}},
            {"input": [{"source": text}]},
        )
        return _first_target(data)

    async def aclose(self) -> None:
        await self._http.aclose()


# ---------------------------------------------------------------- mock client


def silent_wav_b64(ms: int = 300, rate: int = 16000) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * (rate * ms // 1000))
    return base64.b64encode(buf.getvalue()).decode()


class MockBhashiniClient:
    """Answers from fixtures/ so the app runs without keys or network.

    Tests can queue transcripts with `queue_transcripts` to drive a whole session.
    Transliteration uses the rule-based romaniser; translation returns the input unchanged.
    """

    cache_tag = None  # silent audio: never saved to disk

    def __init__(self) -> None:
        self._transcripts: deque[str] = deque()
        self._silence = silent_wav_b64()

    @staticmethod
    def _fixture(name: str) -> dict[str, Any]:
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

    def queue_transcripts(self, *texts: str) -> None:
        self._transcripts.extend(texts)

    async def detect_language(self, wav_b64: str) -> str | None:
        return find_lang_code(_pick(self._fixture("lang_detect.json"), "pipelineResponse"))

    async def asr(self, wav_b64: str, lang: str) -> str:
        if self._transcripts:
            return self._transcripts.popleft()
        return str(_pick(self._fixture(f"asr_{lang}.json"), "pipelineResponse", 0, "output", 0, "source"))

    async def tts(self, text: str, lang: str) -> str:
        return self._silence

    async def transliterate(self, text: str, src: str, tgt: str = "en") -> str:
        from server.normalise.romanise import romanise

        return romanise(text, src) if tgt == "en" else text

    async def translate(self, text: str, src: str, tgt: str) -> str:
        return text

    async def aclose(self) -> None:
        return None


def make_client(settings: Settings) -> SpeechClient:
    provider = settings.provider
    if provider == "mock":
        log.info("speech provider: mock (recorded fixtures, no network)")
        return MockBhashiniClient()
    if provider == "elevenlabs":
        from server.elevenlabs import ElevenLabsClient

        if not (settings.elevenlabs_api_key and settings.elevenlabs_voice_id):
            raise RuntimeError("Set ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID in .env")
        log.warning("speech provider: ElevenLabs STAND-IN for Bhashini (dummy data only)")
        return ElevenLabsClient(settings)
    if not settings.has_keys:
        raise RuntimeError(
            "Set BHASHINI_USER_ID and BHASHINI_ULCA_API_KEY in .env, or SPEECH_PROVIDER=elevenlabs / mock"
        )
    log.info("speech provider: Bhashini")
    return BhashiniClient(settings)
