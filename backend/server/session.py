"""In-memory session state. No database; everything is dropped when the session ends or expires."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field

from server.models import FieldSpec

MAX_ATTEMPTS = 2  # ask, re-ask once, then skip


@dataclass
class Session:
    id: str
    fields: dict[str, FieldSpec]  # insertion order = form order
    region: str
    languages: list[str]
    language: str | None = None
    attempts: dict[str, int] = field(default_factory=dict)
    # option value -> aliases in the chosen language, translated once per session
    option_aliases: dict[str, list[str]] = field(default_factory=dict)
    last_seen: float = field(default_factory=time.monotonic)

    @property
    def lang(self) -> str:
        return self.language or self.region


class SessionStore:
    def __init__(self, ttl_s: int) -> None:
        self._ttl = ttl_s
        self._items: dict[str, Session] = {}

    def create(self, fields: list[FieldSpec], region: str, languages: list[str]) -> Session:
        self.purge()
        s = Session(id=secrets.token_urlsafe(16), fields={f.id: f for f in fields}, region=region, languages=languages)
        self._items[s.id] = s
        return s

    def get(self, sid: str) -> Session | None:
        self.purge()
        s = self._items.get(sid)
        if s:
            s.last_seen = time.monotonic()
        return s

    def drop(self, sid: str) -> None:
        self._items.pop(sid, None)

    def purge(self) -> None:
        cutoff = time.monotonic() - self._ttl
        for sid in [k for k, s in self._items.items() if s.last_seen < cutoff]:
            del self._items[sid]

    def __len__(self) -> int:
        return len(self._items)
