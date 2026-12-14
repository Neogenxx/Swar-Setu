"""Disk cache for TTS of FIXED prompts only (questions, consent, re-ask...). Never user answers.

Files are server/prompt_audio/<lang>-<hash>.wav. The hash covers the voice tag (provider,
model, voice), the language and the exact text, so a changed prompt or a new voice gets a
new file and a stale one is never played.

The files are committed to git, so a deployed server starts without spending TTS credits.
Build or refresh them with:  python -m server.build_prompts [--prune]
"""

from __future__ import annotations

import base64
import hashlib
import logging
from pathlib import Path

log = logging.getLogger(__name__)


class AudioCache:
    def __init__(self, directory: Path, tag: str | None) -> None:
        """tag=None disables the cache (mock provider: its silent audio is not worth keeping)."""
        self.directory = directory
        self.tag = tag

    def path(self, lang: str, text: str) -> Path | None:
        if self.tag is None:
            return None
        digest = hashlib.sha256(f"{self.tag}\n{lang}\n{text}".encode()).hexdigest()[:20]
        return self.directory / f"{lang}-{digest}.wav"

    def get(self, lang: str, text: str) -> str | None:
        p = self.path(lang, text)
        if p is None or not p.is_file():
            return None
        return base64.b64encode(p.read_bytes()).decode()

    def put(self, lang: str, text: str, audio_b64: str) -> None:
        p = self.path(lang, text)
        if p is None:
            return
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(base64.b64decode(audio_b64))
            tmp.replace(p)  # atomic, so a crash never leaves a half-written file
        except OSError as e:  # read-only disk on some hosts: keep serving from memory
            log.warning("could not save prompt audio: %s", e)
