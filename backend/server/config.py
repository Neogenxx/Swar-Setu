"""Settings, read from environment variables and .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent  # the backend/ folder (holds .env)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    bhashini_user_id: str = ""
    bhashini_ulca_api_key: str = ""
    bhashini_pipeline_id: str = "64392f96daac500b55c543cd"
    bhashini_mock: bool = False
    bhashini_config_url: str = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
    # TODO(10 Dec): confirm from the config response whether lang detection has its own serviceId entry.
    lang_detect_service_id: str = "bhashini/iitmandi/audio-lang-detection/gpu"
    tts_gender: str = "female"

    # Which speech service answers. Bhashini is the target; ElevenLabs is a stand-in until
    # Bhashini keys arrive; mock replays fixtures. BHASHINI_MOCK=1 still forces mock.
    speech_provider: Literal["bhashini", "elevenlabs", "mock"] = "bhashini"
    elevenlabs_api_key: str = ""
    elevenlabs_base_url: str = "https://api.elevenlabs.io"
    elevenlabs_voice_id: str = ""  # pick a voice in your ElevenLabs library
    elevenlabs_tts_model: str = "eleven_v3"  # the only TTS model family that covers Telugu
    elevenlabs_stt_model: str = "scribe_v2"
    elevenlabs_tts_timeout_s: float = 30.0  # eleven_v3 can take >10 s on long prompts
    tts_concurrency: int = 2  # parallel TTS calls when building prompts; plans limit concurrent requests

    http_timeout_s: float = 10.0
    # Sites allowed to call this API: the front-end's address. Defaults cover the local front-end
    # (python -m http.server 5500). In production set ALLOWED_ORIGINS to the static site's URL.
    allowed_origins: list[str] = ["http://localhost:5500", "http://127.0.0.1:5500"]
    session_ttl_s: int = 30 * 60
    pregenerate_prompts: bool = True  # load saved prompt audio at startup; generate only what's missing
    prompt_audio_dir: Path = ROOT / "server" / "prompt_audio"

    @property
    def has_keys(self) -> bool:
        return bool(self.bhashini_user_id and self.bhashini_ulca_api_key)

    @property
    def provider(self) -> str:
        return "mock" if self.bhashini_mock else self.speech_provider


@lru_cache
def get_settings() -> Settings:
    return Settings()
