from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from server.bhashini.client import MockBhashiniClient, silent_wav_b64
from server.config import Settings
from server.main import create_app


@pytest.fixture
def settings() -> Settings:
    # never read the developer's .env in tests
    return Settings(_env_file=None, speech_provider="mock", pregenerate_prompts=False)


@pytest.fixture
def api(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def speech(api: TestClient) -> MockBhashiniClient:
    return api.app.state.client  # type: ignore[attr-defined,no-any-return]


@pytest.fixture
def wav() -> str:
    return silent_wav_b64(100)
