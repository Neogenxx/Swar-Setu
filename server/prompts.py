"""Fixed spoken prompts per language, and a TTS cache so turns stay under 3 seconds.

Only fixed text (prompts, labels) is cached, in memory and on disk (server/prompt_audio/,
committed so deploys spend no TTS credits at startup). Anything containing a user's answer is
spoken with cache=False so it is not kept after the request.
Native-language text still needs a check by a native speaker (TODO 11 Dec).
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Literal

from server.audio_cache import AudioCache
from server.bhashini import BhashiniError, SpeechClient
from server.fields import PROMPTS, SHORT_NAMES
from server.models import FieldSpec, Spoken

log = logging.getLogger(__name__)

PromptKey = Literal[
    "consent", "say_anything", "confirm_language", "choose_language", "reask", "skip",
    "readback_intro", "readback_confirm", "done", "error",
]

TEXTS: dict[str, dict[str, str]] = {
    "consent": {
        "hi": "नमस्ते। मैं यह फ़ॉर्म भरने में आपकी मदद करूँगी। आपकी आवाज़ सिर्फ़ फ़ॉर्म भरने के लिए सुनी जाएगी और सेव नहीं होगी। आधार नंबर बोलकर न बताएँ। शुरू करने के लिए हाँ दबाइए।",
        "te": "నమస్కారం. ఈ ఫారం నింపడంలో నేను మీకు సహాయం చేస్తాను. మీ గొంతు ఫారం నింపడానికి మాత్రమే వింటాం, దాన్ని సేవ్ చేయము. ఆధార్ నంబర్ చెప్పకండి. మొదలుపెట్టడానికి అవును నొక్కండి.",
        "ta": "வணக்கம். இந்தப் படிவத்தை நிரப்ப நான் உதவுகிறேன். உங்கள் குரல் படிவத்தை நிரப்ப மட்டுமே கேட்கப்படும், சேமிக்கப்படாது. ஆதார் எண்ணைச் சொல்ல வேண்டாம். தொடங்க ஆம் என்பதை அழுத்துங்கள்.",
        "en": "Hello. I will help you fill this form. Your voice is used only to fill the form and is not saved. Do not say your Aadhaar number. Press yes to start.",
    },
    "say_anything": {
        "hi": "अपनी भाषा में कुछ भी बोलिए।",
        "te": "మీ భాషలో ఏదైనా మాట్లాడండి.",
        "ta": "உங்கள் மொழியில் ஏதாவது பேசுங்கள்.",
        "en": "Say anything in your language.",
    },
    "confirm_language": {
        "hi": "मैं हिंदी में बात करूँगी। क्या यह ठीक है?",
        "te": "నేను తెలుగులో మాట్లాడతాను. సరేనా?",
        "ta": "நான் தமிழில் பேசுகிறேன். சரியா?",
        "en": "I will speak in English. Is that right?",
    },
    "choose_language": {
        "hi": "कृपया अपनी भाषा चुनिए।",
        "te": "దయచేసి మీ భాషను ఎంచుకోండి.",
        "ta": "தயவுசெய்து உங்கள் மொழியைத் தேர்ந்தெடுங்கள்.",
        "en": "Please choose your language.",
    },
    "reask": {
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाई। कृपया फिर से बताइए।",
        "te": "క్షమించండి, నాకు అర్థం కాలేదు. దయచేసి మళ్ళీ చెప్పండి.",
        "ta": "மன்னிக்கவும், எனக்குப் புரியவில்லை. தயவுசெய்து மீண்டும் சொல்லுங்கள்.",
        "en": "Sorry, I did not understand. Please say it again.",
    },
    "skip": {
        "hi": "कोई बात नहीं, यह सवाल छोड़ देते हैं। ऑपरेटर इसे बाद में भर सकते हैं।",
        "te": "పర్వాలేదు, ఈ ప్రశ్నను వదిలేద్దాం. ఆపరేటర్ దీన్ని తర్వాత నింపవచ్చు.",
        "ta": "பரவாயில்லை, இந்தக் கேள்வியை விட்டுவிடலாம். ஆபரேட்டர் இதைப் பிறகு நிரப்பலாம்.",
        "en": "No problem, let's skip this question. The operator can fill it later.",
    },
    "readback_intro": {
        "hi": "अब मैं आपके जवाब पढ़कर सुनाती हूँ।",
        "te": "ఇప్పుడు మీ జవాబులు చదివి వినిపిస్తాను.",
        "ta": "இப்போது உங்கள் பதில்களைப் படித்துக் காட்டுகிறேன்.",
        "en": "Now I will read your answers back.",
    },
    "readback_confirm": {
        "hi": "क्या सब सही है? सही बोलिए, या जो बदलना है उसका नाम बोलिए।",
        "te": "అన్నీ సరిగ్గా ఉన్నాయా? సరి అని చెప్పండి, లేదా మార్చాల్సిన దాని పేరు చెప్పండి.",
        "ta": "எல்லாம் சரியா? சரி என்று சொல்லுங்கள், அல்லது மாற்ற வேண்டியதன் பெயரைச் சொல்லுங்கள்.",
        "en": "Is everything correct? Say correct, or say the name of what to change.",
    },
    "done": {
        "hi": "धन्यवाद। अब फ़ॉर्म जमा किया जा सकता है।",
        "te": "ధన్యవాదాలు. ఇప్పుడు ఫారం సమర్పించవచ్చు.",
        "ta": "நன்றி. இப்போது படிவத்தைச் சமர்ப்பிக்கலாம்.",
        "en": "Thank you. The form can be submitted now.",
    },
    "error": {
        "hi": "माफ़ कीजिए, आवाज़ सेवा अभी काम नहीं कर रही है। कृपया फ़ॉर्म हाथ से भरिए।",
        "te": "క్షమించండి, వాయిస్ సేవ ఇప్పుడు పనిచేయడం లేదు. దయచేసి ఫారంను చేతితో నింపండి.",
        "ta": "மன்னிக்கவும், குரல் சேவை இப்போது வேலை செய்யவில்லை. தயவுசெய்து படிவத்தைக் கையால் நிரப்புங்கள்.",
        "en": "Sorry, the voice service is not working right now. Please fill the form by hand.",
    },
}

YES_WORDS: dict[str, list[str]] = {
    "hi": ["हाँ", "हां", "हा", "जी", "सही", "ठीक", "बिल्कुल"],
    "te": ["అవును", "సరి", "సరే", "ఔను", "అవునండి"],
    "ta": ["ஆம்", "ஆமாம்", "சரி", "ஆமா"],
    "en": ["yes", "yeah", "correct", "right", "ok", "okay"],
}
NO_WORDS: dict[str, list[str]] = {
    "hi": ["नहीं", "ना", "नही", "गलत", "ग़लत"],
    "te": ["కాదు", "వద్దు", "లేదు", "తప్పు"],
    "ta": ["இல்லை", "வேண்டாம்", "தவறு", "இல்ல"],
    "en": ["no", "nope", "wrong"],
}


class PromptBank:
    def __init__(self, client: SpeechClient, disk: AudioCache | None = None) -> None:
        self._client = client
        self._disk = disk or AudioCache(Path("."), None)
        self._audio: dict[tuple[str, str], str] = {}
        self._labels: dict[tuple[str, str], str] = {}
        self.from_disk = 0
        self.generated = 0

    async def speak(self, text: str, lang: str, cache: bool = True, allow_tts: bool = True) -> Spoken:
        """TTS with a memory + disk cache for fixed text. If TTS fails, return the caption alone.

        cache=False (anything containing a user's answer): no memory, no disk.
        allow_tts=False returns cached audio or the caption only (used when the provider is down).
        """
        key = (lang, text)
        if cache and key not in self._audio:
            saved = self._disk.get(lang, text)
            if saved:
                self._audio[key] = saved
                self.from_disk += 1
        if key in self._audio:
            return Spoken(text=text, audio=self._audio[key])
        if not allow_tts:
            return Spoken(text=text, audio=None)
        try:
            audio = await self._client.tts(text, lang)
        except BhashiniError as e:
            log.warning("TTS failed (%s): %s", lang, e)
            return Spoken(text=text, audio=None)
        if cache:
            self._audio[key] = audio
            self._disk.put(lang, text, audio)
            self.generated += 1
        return Spoken(text=text, audio=audio)

    async def say(self, key: PromptKey, lang: str, allow_tts: bool = True) -> Spoken:
        return await self.speak(TEXTS[key].get(lang, TEXTS[key]["en"]), lang, allow_tts=allow_tts)

    async def field_prompt_text(self, f: FieldSpec, lang: str) -> str:
        if lang in PROMPTS.get(f.id, {}):
            return PROMPTS[f.id][lang]
        return await self.label(f, lang)

    async def label(self, f: FieldSpec, lang: str) -> str:
        """The field label in the user's language: hand-written short name, else translated once."""
        if lang in SHORT_NAMES.get(f.id, {}):
            return SHORT_NAMES[f.id][lang]
        if lang == "en":
            return f.label
        key = (lang, f.label)
        if key not in self._labels:
            try:
                self._labels[key] = await self._client.translate(f.label, "en", lang)
            except BhashiniError:
                return f.label
        return self._labels[key]

    async def fixed_items(self, fields: list[FieldSpec], langs: list[str]) -> list[tuple[str, str]]:
        """Every fixed (text, lang) the widget can play: standard prompts and field questions."""
        items = [(t[lang], lang) for t in TEXTS.values() for lang in langs if lang in t]
        items += [(await self.field_prompt_text(f, lang), lang) for f in fields for lang in langs]
        return list(dict.fromkeys(items))

    async def warm(self, fields: list[FieldSpec], langs: list[str], concurrency: int = 2) -> None:
        """Load every fixed prompt from disk; generate (and save) only the missing ones."""
        sem = asyncio.Semaphore(concurrency)

        async def one(text: str, lang: str) -> None:
            async with sem:
                await self.speak(text, lang)

        await asyncio.gather(*(one(text, lang) for text, lang in await self.fixed_items(fields, langs)))
        log.info("TTS prompts ready: %d from disk, %d generated", self.from_disk, self.generated)
        if self.generated and self._disk.tag:
            log.warning("generated %d new prompt clips: commit server/prompt_audio/ so deploys reuse them",
                        self.generated)
