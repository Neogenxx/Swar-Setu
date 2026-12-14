# PRD: Voice layer for government forms (MVP)

Dec 8, 2026 · @nir

## Overview

The MVP is an embeddable script that lets a worker fill a mock e-Shram registration form by voice in Hindi, Telugu or Tamil, using only Bhashini APIs, with every answer read back before submit. It must be demo-ready by 12 Dec 2026. The why, the problem data and competitors are in the [project brief](<Project Brief Voice layer for government forms.md>).

**Goals**

- A worker who cannot read English completes the form without typing.
- A portal adds the tool with one script tag and no change to its form.
- Field values are valid English data: correct name spelling, dates, phone numbers, dropdown options.
- We publish measured accuracy per language.

**Non-goals for the MVP**

- No chat window. The user never types to a bot.
- No eKYC, document upload, OTP or real submission to a government system.
- No Google Forms support (roadmap: voice link).
- No languages beyond Hindi, Telugu and Tamil.
- No user accounts and no stored personal data.

## Users and success metrics

The MVP is designed for a CSC operator sitting with a worker, and must also work for a worker alone on a phone.

- **Worker (end user):** speaks Hindi, Telugu or Tamil; may not read any script well; uses a basic Android phone.
- **CSC operator (first user):** fills many forms a day; wants speed and fewer errors.
- **Form creator (adopter):** owns the portal page; wants a one-line install.

The targets below are our own goals for the demo, measured on our benchmark. They are not results yet.

| Metric | How measured | MVP target |
| --- | --- | --- |
| Language detected correctly on first utterance | Benchmark clips, per language | 85% or more |
| Field accuracy after normalisation | Exact match to expected value, per field type and language | 80% or more |
| Forms completed without typing | Benchmark sessions | 4 of 5 or more |
| Time to complete the mock form | Stopwatch, benchmark sessions | Under 5 minutes |
| Wait after the user stops speaking | Logged per turn | Under 3 seconds median |
| Install effort for a creator | Lines of code added | 1 script tag plus config |

## User flows

**Main flow: worker fills the form**

1. The worker opens the mock e-Shram page and sees a large mic button whose label rotates through Devanagari, Telugu, Tamil and Latin scripts.
2. The tool asks for consent in the region's default language and shows a short on-screen notice. The worker says yes or taps the button.
3. The worker says anything. Bhashini detects the language, and the tool confirms it aloud: "I will speak in Telugu. Is that right?"
   - Not detected or not confirmed: offer the browser language, then the creator-set region, then language chips in native scripts.
4. For each field, the tool reads the label aloud and listens.
5. The answer is transcribed, normalised for the field type and shown filled in the real form field.
   - Low confidence or invalid value (for example a 9-digit phone number): ask again once, then offer to skip the field for the operator.
6. After the last field, the tool reads every answer back in the worker's language.
7. The worker says "correct" or names a field to change. A changed field loops back to step 4 for that field only.
8. The submit button is enabled only after the worker confirms.

**Operator mode**

The operator starts the session and sees the English values fill in as the worker speaks. The operator can correct a field by typing, and the tool reads the corrected value back to the worker.

**Creator flow**

1. Add one script tag and a config naming the fields, their types and dropdown options.
2. Optionally set a default region and language list.
3. Load the page; the mic button appears over the existing form.

## Functional requirements

P0 items must work in the 12 Dec demo; P1 items are built if time allows; P2 is roadmap.

| ID | Requirement | Priority |
| --- | --- | --- |
| F1 | One script tag plus a JSON config adds the widget to any HTML form | P0 |
| F2 | Large mic button with a label rotating through Indian scripts; no chat window | P0 |
| F3 | Spoken language identification via Bhashini on the first utterance, confirmed aloud | P0 |
| F4 | Fallbacks: browser language, creator-set region, native-script language chips | P0 |
| F5 | Each field label read aloud with Bhashini TTS in the chosen language | P0 |
| F6 | Spoken answer transcribed with Bhashini ASR | P0 |
| F7 | Normalise names: transliterate to English spelling | P0 |
| F8 | Normalise dates (spoken day, month, year to DD-MM-YYYY), phone numbers (10 digits) and PIN codes (6 digits) | P0 |
| F9 | Match a spoken answer to a dropdown or radio option (gender, occupation, state) | P0 |
| F10 | Write values into the real form fields and fire input events | P0 |
| F11 | Re-ask on invalid or low-confidence values, once, then allow skip | P0 |
| F12 | Read-back of all answers before submit; submit locked until confirmed | P0 |
| F13 | Change one field by voice during read-back | P0 |
| F14 | Operator mode: live English values, typed corrections read back to the worker | P1 |
| F15 | Spoken consent notice before recording | P0 |
| F16 | Benchmark script that reports accuracy per language and field type | P0 |
| F17 | Auto-read fields from any HTML form without a config | P2 |
| F18 | Google Forms voice link, scheme explainer, document checklist, status check, WhatsApp | P2 |

**Mock e-Shram form fields:** full name (as in Aadhaar), date of birth, gender, mobile number, state, district, PIN code, occupation (dropdown), education (dropdown), bank account holder name. Aadhaar number is shown as a masked, operator-typed field and is never spoken.

## Non-functional requirements

| Area | Requirement |
| --- | --- |
| Latency | Under 3 seconds median from end of speech to the next spoken prompt; show a "listening" and "thinking" state at all times |
| Privacy | Audio is processed in memory and not stored; transcripts are discarded when the session ends; benchmark recordings use volunteers with written consent and dummy data only |
| Aadhaar and identifiers | Aadhaar is never spoken, transcribed or sent to any API; it is a masked field the operator types; logs never contain field values |
| Consent | Spoken and on-screen notice before the mic turns on; the user can stop at any time and the form keeps what was filled |
| Security | Bhashini keys stay on the FastAPI server, never in the browser script; HTTPS only; CORS limited to registered creator domains |
| Accessibility | WCAG 2.1 AA as required by GIGW 3.0: keyboard access, screen-reader labels, large touch targets, high contrast, captions of every spoken prompt |
| Low-end devices | Works on Chrome for Android on a basic phone; widget script under 50 KB; usable on a slow mobile connection |
| Non-intrusive | Does not change the host form's markup or validation; removing the script tag leaves the form as it was |
| Failure handling | If Bhashini is unreachable, say so in the chosen language and fall back to the normal form |

## Architecture

Three parts: a browser widget, a FastAPI server that holds the Bhashini keys and the normalisation logic, and Bhashini's APIs.

| Component | Responsibility |
| --- | --- |
| Widget (vanilla JS, one file) | Mic button, recording, playing audio, reading the form config, writing values into fields, read-back screen |
| FastAPI server | Session state, calls to Bhashini, normalisation rules, validation, benchmark endpoint |
| Bhashini spoken language identification | Detects the language from the first clip ([API docs](https://dibd-bhashini.gitbook.io/bhashini-apis/audio-language-detection-compute-call/request-payload)) |
| Bhashini ASR | Speech to text in the chosen language |
| Bhashini TTS | Field prompts and read-back in the chosen language |
| Bhashini translation and transliteration | Names to English spelling; free-text answers to English; dropdown options into the user's language for matching |

**One turn, end to end:** the widget records a clip and sends it to the server; the server runs ASR, then normalises and validates the value for that field type; the server returns the value plus the next prompt as TTS audio; the widget fills the field and plays the prompt.

**Dropdown matching:** the server translates each option into the user's language once per session, then matches the transcript to the nearest option, with an exact-number or keyword rule first and fuzzy matching second.

## Accuracy benchmark

We report measured accuracy per language, which no competitor in our research publishes. The set is small and honest about its size.

- **Set:** 20 to 30 recorded answers per language across field types (name, date, phone, PIN, dropdown), plus 10 first-utterance clips per language for detection.
- **Speakers:** at least 3 volunteers per language with written consent, using dummy personal data. Include at least one noisy recording per speaker.
- **Measures:** detection accuracy; field accuracy (exact match after normalisation) by field type; forms completed without typing; median latency per turn.
- **Output:** one table per language in the README and the demo, with the clip count shown beside every number.
- **Context:** the IISc FormBharo study found completion drops by up to 41 points on real speech ([paper](https://arxiv.org/pdf/2608.06027)), so we test on real recordings, not synthetic audio.

## Risks

The biggest risk is Bhashini API access or latency on day 1; everything else has a workable fallback.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Bhashini API keys or quota delayed | Blocks the build | Register on day 1 morning; build against recorded API responses until keys arrive |
| Slow pipeline (detection, ASR, TTS in sequence) | Laggy demo | Cache TTS of every field prompt per language at start; show clear waiting states |
| Short or code-mixed first utterance misdetected | Wrong language | Confirm the language aloud; native-script chips as fallback |
| Names transliterated wrongly | Repeats the Aadhaar mismatch problem | Read the English spelling back letter by letter on request; operator can type a correction |
| Spoken dates and numbers vary ("pachees", "two five", mixed English) | Invalid values | Rule-based parsers per language, tested on the benchmark set |
| Users expect it to submit to the real portal | Misleading demo | Label the page a mock in every screen and the README |
| Scope creep from the roadmap | Missed deadline | P0 list is frozen; anything else goes to the roadmap slide |
| It does not fix eKYC or missing documents | Overclaiming | State this limit in the pitch and README |

## Day-by-day plan

Each day ends with something that runs; the demo is frozen on 12 Dec so 13 to 15 Dec go to the application.

| Day | Build | Done when |
| --- | --- | --- |
| 8 Dec (tonight) | Register for Bhashini API keys; set up repo, FastAPI skeleton and mock e-Shram page | Keys requested; page loads |
| 9 Dec | Widget shell (mic, recording, config); server calls to language detection, ASR and TTS for one language | Speak Hindi, hear a field read back |
| 10 Dec | All 3 languages; language confirm and fallbacks; field filling; name, date, phone and PIN normalisers | Mock form fills end to end in Hindi |
| 11 Dec | Dropdown matching; re-ask and skip; read-back and change-a-field; consent; record benchmark clips | Full flow in all 3 languages |
| 12 Dec | Run benchmark; fix worst field type; operator mode if time; README, 2-minute demo video | Demo frozen; accuracy table published |
| 13 to 15 Dec | Application, university sponsorship, pitch deck | Submitted by 15 Dec |

## Open questions

- [ ] Product name for the pitch.
- [ ] Do Bhashini keys arrive in time, and what are the rate limits?
- [ ] Who are the 3 volunteer speakers per language for the benchmark?
- [ ] Host the demo publicly, or show it as a video only?
