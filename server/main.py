"""FastAPI app: API routes, static widget and demo page, CORS.

Logs carry field ids and statuses only: never audio, transcripts or field values.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Annotated, AsyncIterator

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from server.audio_cache import AudioCache
from server.bhashini import BhashiniError, SpeechClient, make_client
from server.config import ROOT, Settings, get_settings
from server.fields import MOCK_ESHRAM_FIELDS, enrich
from server.interpret import interpret, prepare_language, speakable, which_field, yes_no
from server.models import (
    AnswerOut,
    AudioIn,
    DetectOut,
    FieldSpec,
    LanguageIn,
    Ok,
    ReadbackAnswerOut,
    ReadbackIn,
    ReadbackItem,
    ReadbackOut,
    SessionCreate,
    SessionCreated,
    Spoken,
    UserLang,
    YesNoOut,
)
from server.prompts import PromptBank, PromptKey
from server.session import MAX_ATTEMPTS, Session, SessionStore

log = logging.getLogger("voice_form")


# ---------------------------------------------------------------- dependencies


def get_client(request: Request) -> SpeechClient:
    return request.app.state.client


def get_prompts(request: Request) -> PromptBank:
    return request.app.state.prompts


def get_session(sid: str, request: Request) -> Session:
    s = request.app.state.store.get(sid)
    if s is None:
        raise HTTPException(404, "session not found or expired")
    return s


Client = Annotated[SpeechClient, Depends(get_client)]
Prompts = Annotated[PromptBank, Depends(get_prompts)]
Sess = Annotated[Session, Depends(get_session)]


def get_field(s: Session, fid: str) -> FieldSpec:
    if fid not in s.fields:
        raise HTTPException(404, "unknown field")
    return s.fields[fid]


# ---------------------------------------------------------------- app


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        client = make_client(settings)
        app.state.client = client
        app.state.store = SessionStore(settings.session_ttl_s)
        app.state.prompts = PromptBank(client, AudioCache(settings.prompt_audio_dir, client.cache_tag))
        warm: asyncio.Task[None] | None = None
        if settings.pregenerate_prompts:

            async def _warm() -> None:
                try:
                    await app.state.prompts.warm(MOCK_ESHRAM_FIELDS, ["hi", "te", "ta"], settings.tts_concurrency)
                except Exception:  # never take the server down over a cache
                    log.exception("prompt pre-generation failed")

            warm = asyncio.create_task(_warm())
        yield
        if warm:
            warm.cancel()
        await client.aclose()

    app = FastAPI(title="Voice layer for government forms", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(BhashiniError)
    async def bhashini_down(request: Request, exc: BhashiniError) -> JSONResponse:
        """Say so in the user's language; the widget then hands back to the normal form."""
        log.warning("Bhashini unavailable: %s", exc)
        sid = request.path_params.get("sid")
        s = request.app.state.store.get(sid) if sid else None
        speech = await request.app.state.prompts.say("error", s.lang if s else "hi", allow_tts=False)
        return JSONResponse(status_code=503, content={"error": "bhashini_unavailable", "speech": speech.model_dump()})

    # ------------------------------------------------------------ routes

    @app.get("/health")
    async def health() -> dict[str, object]:
        return {"ok": True, "provider": settings.provider}

    @app.post("/api/sessions")
    async def create_session(body: SessionCreate, request: Request, prompts: Prompts) -> SessionCreated:
        store: SessionStore = request.app.state.store
        s = store.create([enrich(f) for f in body.fields], body.region, list(body.languages))
        log.info("session started: %d fields", len(s.fields))
        return SessionCreated(session_id=s.id, consent=await prompts.say("consent", s.region))

    @app.delete("/api/sessions/{sid}")
    async def end_session(sid: str, request: Request) -> Ok:
        request.app.state.store.drop(sid)
        return Ok()

    async def transcribe(client: SpeechClient, body: AudioIn, lang: str) -> str:
        return await client.asr(body.audio, lang) if body.audio else ""

    @app.post("/api/sessions/{sid}/prompts/{key}")
    async def say(key: PromptKey, s: Sess, prompts: Prompts, language: UserLang | None = None) -> Spoken:
        return await prompts.say(key, language or s.lang)

    @app.post("/api/sessions/{sid}/detect")
    async def detect(body: AudioIn, s: Sess, client: Client, prompts: Prompts) -> DetectOut:
        if not body.audio:
            return DetectOut(language=None)
        lang = await client.detect_language(body.audio)
        log.info("language detected: %s", lang)
        if lang not in s.languages:
            return DetectOut(language=None)
        return DetectOut(language=lang, confirm=await prompts.say("confirm_language", lang))  # type: ignore[arg-type]

    @app.post("/api/sessions/{sid}/language")
    async def set_language(body: LanguageIn, s: Sess, client: Client, background: BackgroundTasks) -> Ok:
        if body.language not in s.languages:
            raise HTTPException(400, "language not offered on this form")
        s.language = body.language
        s.option_aliases.clear()
        background.add_task(prepare_language, s, client)
        return Ok()

    @app.post("/api/sessions/{sid}/yesno")
    async def yesno(body: AudioIn, s: Sess, client: Client, language: UserLang | None = None) -> YesNoOut:
        """Yes/no in `language` (the one being confirmed) or the session language."""
        lang = language or s.lang
        transcript = await transcribe(client, body, lang)
        return YesNoOut(answer=yes_no(transcript, lang), transcript=transcript)  # type: ignore[arg-type]

    @app.post("/api/sessions/{sid}/fields/{fid}/prompt")
    async def field_prompt(fid: str, s: Sess, prompts: Prompts) -> Spoken:
        f = get_field(s, fid)
        s.attempts[fid] = 0
        return await prompts.speak(await prompts.field_prompt_text(f, s.lang), s.lang)

    @app.post("/api/sessions/{sid}/fields/{fid}/answer")
    async def field_answer(fid: str, body: AudioIn, s: Sess, client: Client, prompts: Prompts) -> AnswerOut:
        f = get_field(s, fid)
        transcript = await transcribe(client, body, s.lang)
        value = await interpret(client, f, transcript, s.lang, s.option_aliases) if transcript.strip() else None
        if value:
            s.attempts[fid] = 0
            log.info("field %s: filled", fid)
            return AnswerOut(status="filled", value=value, transcript=transcript)
        s.attempts[fid] = s.attempts.get(fid, 0) + 1
        status = "skip" if s.attempts[fid] >= MAX_ATTEMPTS else "reask"
        log.info("field %s: %s", fid, status)
        return AnswerOut(status=status, transcript=transcript, speech=await prompts.say(status, s.lang))

    @app.post("/api/sessions/{sid}/readback")
    async def readback(body: ReadbackIn, s: Sess, client: Client, prompts: Prompts) -> ReadbackOut:
        items: list[ReadbackItem] = []
        filled: list[tuple[FieldSpec, str, str]] = []
        for f in s.fields.values():
            value = (body.values.get(f.id) or "").strip()[:200] or None
            label = await prompts.label(f, s.lang)
            items.append(ReadbackItem(field_id=f.id, label=label, value=value))
            if value:
                filled.append((f, label, value))
        said = await asyncio.gather(*(speakable(client, s, f, v) for f, _, v in filled))
        # answers contain personal data: never cached
        answers = await asyncio.gather(
            *(prompts.speak(f"{label}: {sv}.", s.lang, cache=False) for (_, label, _), sv in zip(filled, said))
        )
        speech = [await prompts.say("readback_intro", s.lang), *answers, await prompts.say("readback_confirm", s.lang)]
        return ReadbackOut(items=items, speech=speech)

    @app.post("/api/sessions/{sid}/readback/answer")
    async def readback_answer(body: AudioIn, s: Sess, client: Client, prompts: Prompts) -> ReadbackAnswerOut:
        transcript = await transcribe(client, body, s.lang)
        if yes_no(transcript, s.lang) == "yes":
            log.info("read-back confirmed")
            return ReadbackAnswerOut(status="confirmed", transcript=transcript, speech=await prompts.say("done", s.lang))
        labels = {f.id: await prompts.label(f, s.lang) for f in s.fields.values()}
        fid = which_field(transcript, labels)
        if fid:
            log.info("read-back: change %s", fid)
            return ReadbackAnswerOut(status="change", field_id=fid, transcript=transcript)
        return ReadbackAnswerOut(
            status="unclear", transcript=transcript, speech=await prompts.say("readback_confirm", s.lang)
        )

    # ------------------------------------------------------------ static files

    app.mount("/widget", StaticFiles(directory=ROOT / "widget"), name="widget")
    app.mount("/demo", StaticFiles(directory=ROOT / "demo", html=True), name="demo")

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse("/demo/")

    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
app = create_app()
