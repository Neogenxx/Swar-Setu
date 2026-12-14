"""Accuracy per language and field type, measured on real recordings.

    cd backend
    python benchmark/run.py [--clips benchmark/clips] [--expected benchmark/expected.csv]

expected.csv columns: clip,language,field_id,expected
  - field_id is a mock e-Shram field id (full_name, dob, mobile, ...), or "detect" for a
    first-utterance clip used for language detection (expected = hi / te / ta).
  - expected is the exact form value after normalisation (e.g. 15-08-1990, 9876543210, Male).
Clips live in benchmark/clips/ (gitignored: volunteer audio is never committed).

Every number is printed with its clip count, and the speech provider is named in the output:
a result measured with the ElevenLabs stand-in is not a Bhashini result.
The mock provider is refused, since fixture answers would give meaningless numbers.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import csv
import datetime as dt
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server.bhashini import BhashiniError, make_client  # noqa: E402
from server.config import get_settings  # noqa: E402
from server.fields import MOCK_ESHRAM_FIELDS  # noqa: E402
from server.interpret import interpret  # noqa: E402

LANGS = {"hi": "Hindi", "te": "Telugu", "ta": "Tamil"}
KINDS = ["detect", "name", "date", "phone", "pin", "dropdown", "text"]
HEADERS = ["Detection (first utterance)", "Name", "Date", "Phone", "PIN", "Dropdown", "District (text)"]


def cell(ok: int, n: int) -> str:
    return f"{100 * ok / n:.0f}% ({ok}/{n})" if n else "–"


async def run(clips: Path, expected: Path) -> str:
    settings = get_settings()
    if settings.provider == "mock":
        sys.exit("The benchmark needs a live provider (SPEECH_PROVIDER=bhashini or elevenlabs), not mock.")
    client = make_client(settings)
    fields = {f.id: f for f in MOCK_ESHRAM_FIELDS}
    score: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    latency: dict[str, list[float]] = defaultdict(list)
    missing = 0

    with expected.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    try:
        for row in rows:
            lang, fid, want = row["language"].strip(), row["field_id"].strip(), row["expected"].strip()
            path = clips / row["clip"].strip()
            if not path.exists():
                missing += 1
                continue
            audio = base64.b64encode(path.read_bytes()).decode()
            t0 = time.perf_counter()
            try:
                if fid == "detect":
                    kind, got = "detect", await client.detect_language(audio)
                else:
                    f = fields[fid]
                    kind = f.type
                    got = await interpret(client, f, await client.asr(audio, lang), lang)
            except BhashiniError as e:
                print(f"  {row['clip']}: provider error ({e})", file=sys.stderr)
                got = None
            latency[lang].append(time.perf_counter() - t0)
            s = score[(lang, kind)]
            s[0] += int((got or "").strip().lower() == want.lower())
            s[1] += 1
    finally:
        await client.aclose()

    lines = [
        f"Benchmark {dt.datetime.now():%Y-%m-%d %H:%M}, speech provider: **{settings.provider}**"
        + (" (stand-in, not Bhashini)" if settings.provider != "bhashini" else ""),
        "",
        "| Language | " + " | ".join(HEADERS) + " | Median server time per clip |",
        "| --- " * (len(HEADERS) + 2) + "|",
    ]
    for code, lang_name in LANGS.items():
        cells = [cell(*score[(code, k)]) for k in KINDS]
        med = f"{statistics.median(latency[code]):.2f} s ({len(latency[code])})" if latency[code] else "–"
        lines.append(f"| {lang_name} | " + " | ".join(cells) + f" | {med} |")
    lines += ["", f"Clips listed: {len(rows)}; missing files skipped: {missing}."]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clips", type=Path, default=ROOT / "benchmark" / "clips")
    ap.add_argument("--expected", type=Path, default=ROOT / "benchmark" / "expected.csv")
    args = ap.parse_args()
    report = asyncio.run(run(args.clips, args.expected))
    print(report)
    out = ROOT / "benchmark" / "results" / f"{dt.datetime.now():%Y%m%d-%H%M}-{get_settings().provider}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
