"""Saved prompt audio: reused across restarts, keyed by voice, never used for user answers."""

from __future__ import annotations

import asyncio
from pathlib import Path

from server.audio_cache import AudioCache
from server.bhashini.client import silent_wav_b64
from server.prompts import PromptBank


class CountingTTS:
    def __init__(self, tag: str | None = "test/voice1") -> None:
        self.cache_tag = tag
        self.calls = 0

    async def tts(self, text: str, lang: str) -> str:
        self.calls += 1
        return silent_wav_b64(50)


def bank(tmp: Path, client: CountingTTS) -> PromptBank:
    return PromptBank(client, AudioCache(tmp, client.cache_tag))  # type: ignore[arg-type]


def test_second_start_reads_disk_and_spends_nothing(tmp_path: Path) -> None:
    first = CountingTTS()
    asyncio.run(bank(tmp_path, first).speak("नमस्ते", "hi"))
    assert first.calls == 1 and len(list(tmp_path.glob("hi-*.wav"))) == 1

    restarted = CountingTTS()  # e.g. a fresh deploy with the committed files
    spoken = asyncio.run(bank(tmp_path, restarted).speak("नमस्ते", "hi"))
    assert restarted.calls == 0 and spoken.audio == silent_wav_b64(50)


def test_new_voice_or_text_gets_new_clip(tmp_path: Path) -> None:
    asyncio.run(bank(tmp_path, CountingTTS("test/voice1")).speak("नमस्ते", "hi"))
    other_voice = CountingTTS("test/voice2")
    asyncio.run(bank(tmp_path, other_voice).speak("नमस्ते", "hi"))
    assert other_voice.calls == 1
    assert len(list(tmp_path.glob("*.wav"))) == 2


def test_user_answers_are_never_saved(tmp_path: Path) -> None:
    asyncio.run(bank(tmp_path, CountingTTS()).speak("मोबाइल नंबर: 9 8 7 6", "hi", cache=False))
    assert list(tmp_path.iterdir()) == []


def test_mock_voice_is_not_saved(tmp_path: Path) -> None:
    asyncio.run(bank(tmp_path, CountingTTS(tag=None)).speak("नमस्ते", "hi"))
    assert list(tmp_path.iterdir()) == []
