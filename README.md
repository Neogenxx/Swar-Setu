# Voice layer for government forms

> **Chatbots tell you how to fill the form. This fills it with you.**

An embeddable script that lets someone fill an English government web form by voice, in Hindi, Telugu or Tamil. The tool reads each question aloud in the user's language, fills the real form fields from the spoken answers, and reads every answer back before submit.

I built it for [Bhashini](https://bhashini.gov.in/)'s speech APIs. Until I get Bhashini API access, the demo runs on ElevenLabs as a stand-in speech service.

Built as a portfolio project for the Digital India Bhashini Division (MeitY) internship.

> [!WARNING]
> **The demo page is a MOCK of the e-Shram registration form.** It is not a government site and submits nothing anywhere. Use dummy data only.

> [!NOTE]
> This README describes only what is built. Work that isn't built or measured yet is in [doc/future.md](doc/future.md).

---

## Why

- Only 10.6% of Indians speak English, and 56% do not have Hindi as their first language ([Census 2011](https://en.wikipedia.org/wiki/Multilingualism_in_India)).
- **Translation is not enough.** e-Shram already uses Bhashini to show the portal in many languages. But translated text doesn't help someone who can't read it. What's missing is a way to hear the questions and answer them by speaking.
- 86.5% of adults can use a mobile phone, but only 43.4% can send an email ([NSO CAMS 2022-23](https://theprint.in/india/50-of-indias-internet-users-dont-know-how-to-send-email-a-third-know-online-banking-govt-survey/2308129)).
- Over 80% of e-Shram registrations were done with help at Common Service Centres ([India Forum](https://www.theindiaforum.in/forum/registered-not-reached-why-indias-welfare-schemes-informal-workers-fall-short)). In one study, 71% of people were overcharged there ([India Forum, 2022](https://www.theindiaforum.in/article/common-service-centres-emperor-s-new-clothes)).
- Name spellings that don't match Aadhaar caused 36% of Aadhaar and bank payment failures ([Dvara Research](https://dvararesearch.com/wp-content/uploads/2024/01/State-of-Exclusion-Delivery-of-Government-to-Citizen-Cash-Transfers-in-India.pdf)). The person usually cannot read what was typed in their name.

## How it works

1. **One button.** A large mic button appears over the existing form. Its label cycles through Devanagari, Telugu, Tamil scripts.
2. **Consent first.** A spoken and on-screen notice plays before the mic turns on.
3. **Language from speech.** The user says anything. The speech service detects the language, and the tool asks the user to confirm it out loud. If detection fails, the tool tries the browser language, then the region set by the form's owner, then buttons with each language name written in its own script.
4. **Questions read aloud.** Each question is spoken in the user's language, with a caption on screen.
5. **Answers cleaned and filled.** The speech service transcribes the answer. The server turns it into a valid value (English name spelling, DD-MM-YYYY date, 10-digit phone number, 6-digit PIN code, dropdown option) and the widget writes it into the real field. If a value is invalid, the tool asks once more, then offers to skip.
6. **Read-back.** Every answer is read back in the user's language. The user can say "correct" or name a field to change. Submit stays locked until they confirm.

The script does not change the host form's markup or validation. Remove the script tag and the form works as before.

**What it does not fix:** eKYC failures, missing documents or portals that are down. It only covers filling in the form, and errors made when someone else fills it for you.

## Architecture

```
Browser (front-end)              FastAPI server (back-end)          Speech service
┌──────────────────────┐  audio  ┌───────────────────────────┐      ┌──────────────────────┐
│ voice-form.js        │ ──────► │ session state (in memory) │ ───► │ language detection   │
│  mic, recording,     │         │ speech client + saved     │      │ speech to text       │
│  playback, fill      │ ◄────── │   prompt audio            │ ◄─── │ text to speech       │
│  fields, read-back   │ value + │ normalisers + validation  │      │                      │
└──────────────────────┘ prompt  │ dropdown matching         │      │ Bhashini, or the     │
                          audio  └───────────────────────────┘      │ ElevenLabs stand-in  │
                                                                    └──────────────────────┘
```

Each turn works like this. The widget records a 16 kHz mono WAV clip and sends it to the server. The server transcribes it, then normalises and checks the value. It returns the value together with the next question as audio.

The audio for every fixed question in all three languages is generated once and saved in `backend/server/prompt_audio/`. Questions play without waiting for text-to-speech, and restarts and deploys spend no credits on them.

**Speech services.** `SPEECH_PROVIDER` picks one of three:
- `bhashini`: written to the Bhashini API docs and tested with recorded responses. It hasn't been run against the live API yet.
- `elevenlabs`: the stand-in in use now.
- `mock`: recorded responses, for tests.

The full workflow, from tapping the mic to submitting, is drawn in [doc/workflow.svg](doc/workflow.svg).

**Speech-service keys stay on the server only.** The browser script never sees them.

## Repository layout

The project has two parts that are deployed separately: a static **front-end** (the page and the widget, served by any static host) and a **back-end** API (FastAPI, holds the speech-service keys). The browser loads the page from the front-end and calls the back-end across origins.

```
frontend/                 static files only: no dependencies
  index.html              mock e-Shram page that includes the widget
  build.js                writes config.js (the API's address) from BACKEND_URL: node build.js
  .env.example            BACKEND_URL template; copy to frontend/.env
  widget/
    voice-form.js         the embeddable script (vanilla JS, ES2017, < 50 KB)

backend/                  the voice API (Python 3.11+)
  requirements.txt        runtime dependencies (what the deployed API installs)
  requirements-dev.txt    + test tools, for local development
  pyproject.toml          pytest settings
  .env.example            settings template; copy to backend/.env
  server/
    main.py               FastAPI app, API routes, CORS
    config.py             settings from backend/.env
    bhashini/
      client.py           Bhashini config + compute calls, cached per task and language
      fixtures/           recorded API responses for mock mode
    elevenlabs.py         stand-in speech provider until Bhashini access arrives
    session.py            in-memory session state (no database)
    prompts.py            fixed spoken prompts per language, TTS cache
    audio_cache.py        saved audio of the fixed prompts
    build_prompts.py      generates that audio once: python -m server.build_prompts
    prompt_audio/         the saved prompt audio (committed; no user data)
    interpret.py          transcript -> field value, shared by the API and the benchmark
    normalise/            name, date, phone, pin, dropdown, numbers, romanise
    fields.py             mock e-Shram prompts, short names and spoken aliases
    models.py             request and response models
  benchmark/              run.py, expected.csv, results/ (audio clips are not committed)
  tests/                  pytest, mirrors server/

doc/                      PRD, project brief, workflow diagram, future work
```

## Getting started

**Requirements:** Python 3.11+, and Node to run `frontend/build.js`. For live speech you need keys for a speech service: an ElevenLabs API key for the stand-in, or Bhashini credentials (request them through the [Bhashini API docs](https://bhashini.gitbook.io/bhashini-apis/)). Without keys, run in mock mode.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
cd backend
pip install -r requirements-dev.txt
cp .env.example .env               # Windows: copy .env.example .env
```

The front-end has no dependencies to install.

Edit `backend/.env`:

```ini
SPEECH_PROVIDER=elevenlabs   # bhashini | elevenlabs | mock
ELEVENLABS_API_KEY=
ELEVENLABS_VOICE_ID=

# for SPEECH_PROVIDER=bhashini
BHASHINI_USER_ID=
BHASHINI_ULCA_API_KEY=
BHASHINI_PIPELINE_ID=64392f96daac500b55c543cd
BHASHINI_MOCK=0              # 1 = recorded responses, whatever SPEECH_PROVIDER says
```

Run the two parts in two terminals:

```bash
# terminal 1: back-end API on http://localhost:8000
cd backend
uvicorn server.main:app --reload

# terminal 2: front-end on http://localhost:5500
python -m http.server 5500 --directory frontend
# open http://localhost:5500/
```

The page finds the API through the widget's `data-server` attribute, which `frontend/index.html` fills from `config.js`. No address is written in the code: `node build.js` (in `frontend/`) writes `config.js` from the `BACKEND_URL` setting in `frontend/.env` (copy `.env.example`). Without `config.js` the page uses the local API, `http://localhost:8000`. The API only accepts calls from the sites listed in `ALLOWED_ORIGINS` (the local front-end by default).

## Deploying

The two parts deploy separately, and each gets the other's address as a setting, not in the code, so either can move to another host by copying its settings over.

| | Back-end (e.g. Render) | Front-end (e.g. Vercel) |
|---|---|---|
| Root directory | `backend` | `frontend` |
| Build command | `pip install -r requirements.txt` | `node build.js` |
| Start / output | `uvicorn server.main:app --host 0.0.0.0 --port $PORT` | output directory `.` |
| Settings | keys from `backend/.env`, and `ALLOWED_ORIGINS=["https://<front-end address>"]` | `BACKEND_URL=https://<back-end address>` |

Run one back-end instance only: sessions are kept in memory. A free instance that sleeps when idle can be kept awake by visiting `/health` every 10 minutes (e.g. with cron-job.org).

Chrome needs a secure context to use the microphone. `localhost` counts as one. On any other host, serve the page over HTTPS.

## Adding it to a form

Add one script tag and a config. The config names each field, says what type it is, and lists dropdown options:

```html
<script
  src="https://your-frontend.example/widget/voice-form.js"
  data-server="https://your-api.example"
  data-config="#voice-form-config"
  defer></script>

<script type="application/json" id="voice-form-config">
{
  "region": "hi",
  "languages": ["hi", "te", "ta"],
  "fields": [
    { "selector": "#full_name", "type": "name",  "label": "Full name as in Aadhaar" },
    { "selector": "#dob",       "type": "date",  "label": "Date of birth" },
    { "selector": "#mobile",    "type": "phone", "label": "Mobile number" },
    { "selector": "#pin",       "type": "pin",   "label": "PIN code" },
    { "selector": "#gender",    "type": "dropdown", "label": "Gender",
      "options": ["Male", "Female", "Transgender"] }
  ]
}
</script>
```

## Testing and benchmark

```bash
cd backend
pytest                       # unit tests; no network, uses recorded responses
python benchmark/run.py      # accuracy per language and field type
```

`benchmark/run.py` runs recorded clips (`benchmark/clips/`, never committed) against the expected values in `benchmark/expected.csv`. It prints accuracy per language and field type, with the clip count beside every number, and names the speech service it was measured on. The recordings and results are in [doc/future.md](doc/future.md).

## Privacy and safety

- **Aadhaar is never spoken, recorded, transcribed or sent to any API.** It is a masked field the operator types.
- Audio is processed in memory and never stored. Transcripts are dropped when the session ends.
- Logs never contain field values.
- The mic turns on only after spoken and on-screen consent. The user can stop at any time, and the form keeps whatever was already filled.
- If the speech service can't be reached, the tool says so in the user's language and leaves the normal form usable.
- With the ElevenLabs stand-in, audio is processed outside India, so the demo is for dummy data only.
- Bhashini APIs are meant for proof-of-concept use. Production use needs approval from the Bhashini team.

## What's built

- Mock e-Shram form, in Hindi, Telugu and Tamil
- Embeddable widget: one script tag plus a JSON config
- Spoken and on-screen consent before the mic turns on
- Language detection with spoken confirmation, and fallbacks (browser language, the form's region, language buttons)
- Questions read aloud from saved audio, with captions
- Name, date, phone, PIN and dropdown answers, cleaned into valid form values
- Ask again once, then allow skip
- Read-back with change-a-field; submit stays locked until the user confirms
- Benchmark script
- Front-end and back-end deployed separately, with addresses set as settings

What comes next is in [doc/future.md](doc/future.md).

## Related work

| Tool | What it lacks compared with this project |
| --- | --- |
| [AwaazForm](https://github.com/shagunmishra1205/awaazform) | Used by the person filling the form, not added by the portal; not Bhashini; no accuracy numbers |
| [Form Saathi](https://github.com/DeathsDen/form-saathi) | Separate Streamlit app the user opens; built on Sarvam AI |
| [FormBharo](https://arxiv.org/pdf/2608.06027) (ARTPARK, IISc) | Phone calls only, Hindi only |
| [TypelessForm](https://typelessform.com/) | Doesn't read questions aloud; Indian languages not listed |

## Acknowledgements

Built for the speech and language APIs of [Bhashini](https://bhashini.gov.in/), Digital India Bhashini Division, MeitY. The demo currently uses [ElevenLabs](https://elevenlabs.io/) as a stand-in. This project is independent and is not endorsed by Bhashini, MeitY or ElevenLabs.
