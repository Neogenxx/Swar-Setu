"""Generate the saved audio for every fixed prompt, so servers start without spending TTS credits.

    cd backend
    python -m server.build_prompts            # generate only what's missing
    python -m server.build_prompts --prune    # also delete clips no longer used (old text or voice)

Then commit backend/server/prompt_audio/. Run again after changing a prompt, the voice or the model:
only the changed clips are generated. Fixed prompts only; user answers are never saved.
"""

from __future__ import annotations

import argparse
import asyncio

from server.audio_cache import AudioCache
from server.bhashini import make_client
from server.config import get_settings
from server.fields import MOCK_ESHRAM_FIELDS
from server.prompts import PromptBank

LANGS = ["hi", "te", "ta"]


async def build(prune: bool) -> None:
    settings = get_settings()
    client = make_client(settings)
    if client.cache_tag is None:
        raise SystemExit(f"Provider '{settings.provider}' has no real voice to save. Set SPEECH_PROVIDER in .env.")
    disk = AudioCache(settings.prompt_audio_dir, client.cache_tag)
    bank = PromptBank(client, disk)
    try:
        await bank.warm(MOCK_ESHRAM_FIELDS, LANGS, settings.tts_concurrency)
        wanted = {disk.path(lang, text) for text, lang in await bank.fixed_items(MOCK_ESHRAM_FIELDS, LANGS)}
    finally:
        await client.aclose()

    missing = [p for p in wanted if p is None or not p.is_file()]
    print(f"voice: {client.cache_tag}")
    print(f"clips: {len(wanted)} needed, {bank.from_disk} already saved, {bank.generated} generated now")
    if missing:
        print(f"WARNING: {len(missing)} clips failed to generate (see log); run again")
    if prune:
        stale = [p for p in settings.prompt_audio_dir.glob("*.wav") if p not in wanted]
        for p in stale:
            p.unlink()
        print(f"pruned: {len(stale)} unused clips")
    print("Now commit server/prompt_audio/ so deployed servers reuse these clips.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prune", action="store_true", help="delete clips for old text or another voice")
    asyncio.run(build(ap.parse_args().prune))


if __name__ == "__main__":
    main()
