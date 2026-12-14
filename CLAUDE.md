# CLAUDE.md

Working notes for Claude Code on this repo. Keep this file short and current.

## What we're building

A voice layer for Indian government forms, for workers who only speak their native language. The MVP is a **mock e-Shram registration page** plus an **embeddable widget** (one script tag) that:

1. Detects the user's spoken language with Bhashini (Hindi, Telugu, Tamil only).
2. Reads each field label aloud (Bhashini TTS) and fills the field from the spoken answer (Bhashini ASR + our normalisers).
3. Reads every answer back; submit stays locked until the user confirms.

It is a portfolio project for the Bhashini (DIBD/MeitY) internship. **Demo freezes on 12 Dec 2026.** The full spec is the PRD: https://claude.ai/artifact/PMQ9CfHtJQrp5nKgKBbQBS (brief: https://claude.ai/artifact/QYAWPCjuumUCVeK6Cv45oY).

## Stack

- **Server:** Python 3.11, FastAPI, uvicorn, httpx (async), pydantic-settings, rapidfuzz (dropdown matching), pytest.
- **Widget:** one vanilla JS file, no framework, no build step, under 50 KB.
- **Demo page:** static HTML/CSS mock of e-Shram. Clearly labelled "MOCK, not a government site".
- **Deployed apart:** `frontend/` on a static host; `backend/` (API only, no static files) on its own host. The page reaches the API through the widget's `data-server`; the API allows the page's site via `ALLOWED_ORIGINS` (CORS). One back-end process only: sessions are in memory.

## Folder layout

```
frontend/                 # static, no dependencies, no build
  index.html              # mock e-Shram page that includes the widget
  widget/voice-form.js    # the embeddable script
backend/                  # run every Python command from here
  requirements.txt        # runtime deps (deployed); requirements-dev.txt adds pytest
  .env / .env.example     # settings; keys only here
  server/
    main.py               # FastAPI app, API routes, CORS
    config.py             # settings from backend/.env
    bhashini/client.py    # config call + compute call, cached per task/language; SpeechClient protocol
    bhashini/fixtures/    # recorded API responses for mock mode
    elevenlabs.py         # stand-in provider
    session.py            # in-memory session state (no DB)
    prompts.py, audio_cache.py, build_prompts.py, prompt_audio/   # fixed prompts + saved audio
    interpret.py          # transcript -> value
    normalise/            # one module per field type: name, date, phone, pin, dropdown
    fields.py             # mock e-Shram field config
  benchmark/              # run.py, clips/ (gitignored), expected.csv, results/
  tests/                  # pytest, mirrors server/
doc/                      # PRD, brief, workflow diagram
```

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
cd backend
pip install -r requirements-dev.txt
cp .env.example .env        # then add your keys
uvicorn server.main:app --reload                    # API on :8000
python -m http.server 5500 --directory ../frontend  # page on :5500 (second terminal)
# open http://localhost:5500/
pytest                      # unit tests, no network
python benchmark/run.py     # accuracy table per language and field type
```

Set `BHASHINI_MOCK=1` in `.env` to use recorded fixtures instead of the live API (for building before keys arrive, and for tests).

**Speech provider** (`SPEECH_PROVIDER` in `.env`): `bhashini` (target), `elevenlabs` (stand-in while Bhashini access is unavailable; `server/elevenlabs.py`: Scribe ASR + language detection, `eleven_v3` TTS, local romaniser instead of transliteration, no translation), or `mock`. All three implement `SpeechClient` in `server/bhashini/client.py`. With the stand-in: dummy data only (audio leaves India), the demo page names the provider, and any benchmark number must say it was not measured on Bhashini.

## Bhashini API notes

Keys live **only** in `.env` and on the server. Never put them in the widget, the demo page, logs or git. `.env` is in `.gitignore`; keep `.env.example` with empty values.

```
BHASHINI_USER_ID=
BHASHINI_ULCA_API_KEY=
BHASHINI_PIPELINE_ID=64392f96daac500b55c543cd
BHASHINI_MOCK=0
```

Two calls per task (docs: https://bhashini.gitbook.io/bhashini-apis/):

1. **Config call:** `POST https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline` with headers `userID`, `ulcaApiKey`. Body: `pipelineTasks` (e.g. `{"taskType":"asr","config":{"language":{"sourceLanguage":"hi"}}}`) and `pipelineRequestConfig.pipelineId`. The response gives `pipelineInferenceAPIEndPoint.callbackUrl`, `pipelineInferenceAPIEndPoint.inferenceApiKey.value`, and a `serviceId` per task. **Cache these per task and language at startup**; don't call config on every turn.
2. **Compute call:** `POST` to the `callbackUrl` (usually `https://dhruva-api.bhashini.gov.in/services/inference/pipeline`) with header `Authorization: <inferenceApiKey>`.
   - **ASR:** `config: {language:{sourceLanguage}, serviceId, audioFormat:"wav", samplingRate:16000}`, `inputData.audio[0].audioContent` = base64 WAV.
   - **TTS:** `config: {language:{sourceLanguage}, serviceId, gender:"female"}`, `inputData.input[0].source` = text. Audio comes back base64 in `pipelineResponse[0].audio[0].audioContent`.
   - **Language detection:** `taskType: "audio-lang-detection"`, serviceId `bhashini/iitmandi/audio-lang-detection/gpu` (12 languages incl. hi/te/ta), same audio input. Log the raw response once and confirm the field that holds the language code.
   - **Transliteration / translation:** used for names to English and dropdown options into the user's language. Confirm task names and serviceIds from the config response.

Language codes: `hi`, `te`, `ta`, `en`. Record audio in the browser as **16 kHz mono 16-bit WAV** (AudioContext + PCM encoder); don't send webm. The APIs are meant for proof of concept; production use needs the Bhashini team's OK.

Pre-generate TTS for every field prompt in all 3 languages at startup to keep turns under 3 seconds. Fixed-prompt audio is saved in `server/prompt_audio/` (committed; built with `python -m server.build_prompts [--prune]`), so restarts and deploys spend no TTS credits. User answers are never saved.

## Hard rules

- **Aadhaar is never spoken, recorded, transcribed or sent to any API.** It's a masked field the operator types.
- Don't store audio or transcripts. Session state is in memory and dropped at session end. Logs never contain field values.
- Spoken and on-screen consent before the mic turns on.
- The widget must not change the host form's markup or validation. Fill fields by setting `.value` and dispatching `input` and `change` events.
- If Bhashini fails, say so in the chosen language and fall back to the normal form.
- Every accuracy number we show is measured on our benchmark, with the clip count beside it. Never invent results.

## Coding conventions

- Type hints everywhere; pydantic models for every request and response.
- Async httpx with a timeout (10 s) and one retry on Bhashini calls.
- Normalisers are pure functions (`transcript, lang -> value | None`) with pytest cases per language, including number words ("pachees", "two five") and mixed English.
- Dropdown matching: exact keyword or number rule first, rapidfuzz second, re-ask below the threshold.
- Widget: no dependencies, ES2017, works in Chrome for Android. All UI text in the user's language with captions for every spoken prompt.
- Small commits with clear messages. Don't add a library without a reason.

## Scope for 12 Dec

**P0 (must work in the demo):** script tag + JSON config, mic button with rotating script label, language detection confirmed aloud, fallback language chips, TTS prompts, ASR answers, name/date/phone/PIN normalisers, dropdown matching, re-ask once then skip, read-back with change-a-field, consent, benchmark script.

**P1 if time:** operator mode (live English values, typed corrections read back).

**Not now (roadmap only):** scheme explainer, Google Forms voice link, auto-reading forms without config, extra languages, eKYC, OTP, real submission, accounts, WhatsApp. If a task drifts here, stop and say so.

Plan: 9 Dec widget shell and one-language round trip; 10 Dec all 3 languages and normalisers; 11 Dec dropdowns, read-back, consent, record clips; 12 Dec benchmark, README, demo video, freeze.
