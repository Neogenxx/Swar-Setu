"""Payload building, caching and retries, with httpx.MockTransport (no network)."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from server.bhashini.client import (
    FIXTURES,
    BhashiniClient,
    BhashiniError,
    MockBhashiniClient,
    find_lang_code,
    make_client,
    parse_config_response,
    send_with_retry,
)
from server.config import Settings

CONFIG = json.loads((FIXTURES / "config_response.json").read_text(encoding="utf-8"))


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, bhashini_user_id="u", bhashini_ulca_api_key="k", **kw)  # type: ignore[arg-type]


def test_parse_config_response() -> None:
    svc = parse_config_response(CONFIG, "asr")
    assert svc.service_id == "ai4bharat/conformer-hi-gpu--t4"
    assert svc.callback_url.startswith("https://dhruva-api.bhashini.gov.in")
    with pytest.raises(BhashiniError):
        parse_config_response(CONFIG, "tts")


def test_find_lang_code() -> None:
    data = json.loads((FIXTURES / "lang_detect.json").read_text(encoding="utf-8"))
    assert find_lang_code(data["pipelineResponse"]) == "hi"


def test_asr_caches_config_and_sends_documented_payload() -> None:
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        if "getModelsPipeline" in str(req.url):
            calls.append("config")
            assert req.headers["userID"] == "u" and req.headers["ulcaApiKey"] == "k"
            assert body["pipelineTasks"][0] == {"taskType": "asr", "config": {"language": {"sourceLanguage": "hi"}}}
            return httpx.Response(200, json=CONFIG)
        calls.append("compute")
        assert req.headers["Authorization"] == "REDACTED"
        task = body["pipelineTasks"][0]
        assert task["config"]["serviceId"] == "ai4bharat/conformer-hi-gpu--t4"
        assert task["config"]["samplingRate"] == 16000 and task["config"]["audioFormat"] == "wav"
        assert body["inputData"]["audio"][0]["audioContent"] == "UklGRg=="
        return httpx.Response(200, json={"pipelineResponse": [{"output": [{"source": "नमस्ते"}]}]})

    async def go() -> list[str]:
        c = BhashiniClient(settings(), httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        return [await c.asr("UklGRg==", "hi"), await c.asr("UklGRg==", "hi")]

    assert asyncio.run(go()) == ["नमस्ते", "नमस्ते"]
    assert calls == ["config", "compute", "compute"]


@pytest.mark.parametrize(
    ("statuses", "ok", "attempts"),
    [([503, 200], True, 2), ([503, 503], False, 2), ([429, 200], True, 2), ([401], False, 1), ([409], False, 1)],
)
def test_one_retry_on_5xx_and_429_only(statuses: list[int], ok: bool, attempts: int) -> None:
    seen: list[int] = []

    def handler(req: httpx.Request) -> httpx.Response:
        code = statuses[len(seen)]
        seen.append(code)
        return httpx.Response(code, json=CONFIG, headers={"Retry-After": "0"})

    async def go() -> None:
        c = BhashiniClient(settings(), httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        await c.service("asr", "hi")

    if ok:
        asyncio.run(go())
    else:
        with pytest.raises(BhashiniError):
            asyncio.run(go())
    assert len(seen) == attempts


def test_error_names_the_providers_reason() -> None:
    body = {"detail": {"status": "quota_exceeded", "message": "You have 0 credits left."}}

    async def go() -> None:
        http = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(401, json=body)))
        await send_with_retry(http, "https://example.test/x")

    with pytest.raises(BhashiniError, match="HTTP 401 quota_exceeded: You have 0 credits left."):
        asyncio.run(go())


def test_make_client_picks_provider() -> None:
    assert isinstance(make_client(Settings(_env_file=None, speech_provider="mock")), MockBhashiniClient)
    assert isinstance(make_client(Settings(_env_file=None, bhashini_mock=True)), MockBhashiniClient)
    with pytest.raises(RuntimeError):
        make_client(Settings(_env_file=None, speech_provider="bhashini"))
    with pytest.raises(RuntimeError):
        make_client(Settings(_env_file=None, speech_provider="elevenlabs"))
