# Future work

This is what I haven't built or measured yet. When an item is done, I move it into the [README](../README.md).

## 1. Rate limiting on credits

**Why:** the demo is on a public link, and I want to cap how many speech credits it can spend so the account can't be used up.

While I wait for Bhashini API access, the demo runs on ElevenLabs, which charges **credits**:

- Text to speech is billed per character. `eleven_v3` costs 1 credit per character ([pricing](https://elevenlabs.io/pricing)).
- Speech to text (Scribe) is billed per second of audio, with no minimum. The pricing page lists 330 credits per minute; the [API pricing page](https://elevenlabs.io/pricing/api) gives $0.20 per hour of audio instead.
- Saved prompt audio (`backend/server/prompt_audio/`) costs nothing to play.

**My estimate for one completed form.** This comes from the code; item 2 will measure it.

| Part | What is charged | Estimate |
|---|---|---|
| Text to speech | Only the read-back, because it contains the user's answers and is never saved. The 10 questions and fixed messages are saved audio, so they're free. About 450 characters for 10 fields (Telugu and Tamil run a little longer than Hindi). Played twice if the user changes a field. | ~900 credits |
| Speech to text | About 17 recordings: detecting the language, confirming it, 10 answers, about 2 re-asks, then the read-back answer and one change. Each is about 5 s (speech, plus the 1.2 s of silence the widget waits for; at most 12 s). In total about 1.4 minutes, at 330 credits a minute. | ~470 credits |
| **One form (rounded up)** | | **~1,500 credits** |

**The plan:**

- **Limit:** 3 × one form = **4,500 credits per hour**, shared by all users (about three completed forms an hour).
- **Window:** a rolling 60 minutes. Each charge counts for 60 minutes after it was made and then drops out of the total; there is no reset on the hour.
- **Cost of each call, worked out before the call is sent:**
  - text to speech: characters × `TTS_CREDITS_PER_CHAR`
  - speech to text: audio length (exact from the WAV size: 16 kHz mono 16-bit is 32,000 bytes a second) × `STT_CREDITS_PER_MINUTE` ÷ 60
  - saved prompts: 0
- **New sessions:** refused when less than one form's worth (1,500) is left, so nobody is stopped halfway through a form.
- **If the limit is reached mid-form:** the call is refused. The widget plays the saved "error" message ("the voice service isn't working, please fill the form by hand") and hands back to the normal form. No new audio is needed, so this costs nothing.
- **Settings** (`backend/.env` and the host's settings):
  - `CREDIT_LIMIT_PER_HOUR=4500` (0 = no limit)
  - `TTS_CREDITS_PER_CHAR=1`
  - `STT_CREDITS_PER_MINUTE=330`
- **Code:**
  - a new folder `backend/usage/` with `budget.py`, a rolling-window counter
  - `main.py` sends speech calls through the budget and checks it at session start
  - `config.py` gets the three settings
  - tests in `backend/tests/usage/`
- **Limitation:** the counter is kept in memory, so a restart sets it back to zero. That's fine for a safety cap, but it isn't a record.

## 2. Credits used for each completed form

**Why:** to replace the estimate above with measured numbers, and then set item 1's limit from them.

- **When a record is written:** when the user confirms the read-back (submit unlocked).
- **What each record holds:**
  - time
  - a random session ID, not linked to the person
  - language
  - fields filled (e.g. 10 of 10)
  - text-to-speech characters and credits
  - speech-to-text seconds and credits
  - the number of saved prompts played (free)
  - total credits
- **Never stored:** names, numbers, answers, transcripts or audio. Only counts.
- **Code:**
  - `backend/usage/recorder.py` adds up each session's credits
  - `store.py` saves the record
  - `report.py` prints totals (credits per form, per language)
- **Storage, still to decide:** Render's free plan wipes its disk on restart and redeploy, so a file there would be lost. The options are:
  - a CSV file (fine locally)
  - a free Supabase Postgres table (survives restarts; needs its address and key in the host's settings)
  - both, chosen by settings
- **To check first:** whether ElevenLabs responses state the credits actually charged. The docs list no such header, but the speech-to-text JSON includes `audio_duration_secs`.

## 3. Live Bhashini

The Bhashini client (`backend/server/bhashini/client.py`) is written to the API docs and tested with recorded responses. It hasn't run against the live API, because I don't have access yet. Once I do:

- Run all three tasks (language detection, speech to text, text to speech) live in Hindi, Telugu and Tamil, and switch the demo to `SPEECH_PROVIDER=bhashini`.
- Log the language-detection response once and use the exact field that holds the language code. The code currently tries a few likely fields.
- Confirm from the config response whether language detection has its own `serviceId` entry.
- Confirm the task names and `serviceId`s for transliteration and translation. With ElevenLabs there is no translation, so dropdown options fall back to hand-written aliases.
- Regenerate the saved prompt audio with Bhashini voices: `python -m server.build_prompts --prune`.

## 4. Benchmark recordings and results

`benchmark/run.py` is built. The recordings and the results aren't.

**Recordings:**
- Real recordings, not synthetic audio.
- For each language: 20 to 30 recorded answers across the field types, plus 10 first-utterance clips for language detection.
- At least 3 volunteer speakers per language, who give written consent and use dummy data.
- At least one noisy recording per speaker.
- The clips stay out of git (`benchmark/clips/`).

**Results to fill in.** Every number will come from `benchmark/run.py`, with the clip count beside it and the speech service named. A result measured on ElevenLabs is not a Bhashini result.

| Language | Detection (first utterance) | Name | Date | Phone | PIN | Dropdown | Median turn latency |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Hindi | – | – | – | – | – | – | – |
| Telugu | – | – | – | – | – | – | – |
| Tamil | – | – | – | – | – | – | – |

**Targets** (goals, not results):
- at least 85% correct language detection
- at least 80% field accuracy after normalisation
- a median wait under 3 seconds per turn

## 5. Understanding more ways of speaking

Gaps in the normalisers (`backend/server/normalise/`) and in the read-back:

- **Numbers:**
  - Hindi 32 to 99, which are irregular ("बत्तीस", "नब्बे")
  - years said with "सौ" ("उन्नीस सौ नब्बे"). Today the tool asks again instead of guessing.
  - Telugu and Tamil 10 to 99 ("ఇరవై ఐదు", "இருபத்தைந்து")
  - romanised Hindi beyond 0 to 9 ("pachees")
  - English pairs in phone numbers ("ninety eight seventy six")
- **Dropdowns:** ordinal words such as "बारहवीं" for "12th pass".
- **Read-back:**
  - dates read as spoken words ("15 अगस्त 1990")
  - names spelled letter by letter in English when the user asks

## 6. Native-speaker check

The question text, short field names and spoken aliases (`backend/server/prompts.py`, `backend/server/fields.py`) were written for the demo. A native speaker of Hindi, Telugu and Tamil needs to check each one; I'll do this while recording the benchmark clips.

## 7. Operator mode

A view for the person helping at the counter:
- live English values as they're filled
- typed corrections, which are read back to the user in their language

## Later

- Read the fields of any HTML form without a config
- A "voice link" for Google Forms
- Explaining scheme eligibility by voice
- Spoken document checklists
- Application status checks by voice
- A WhatsApp version
- More languages
