"""The demo page's JSON config (frontend/index.html) and server/fields.py must describe the same form."""

from __future__ import annotations

import json
import re

from server.config import ROOT
from server.fields import MOCK_ESHRAM_FIELDS, PROMPTS, SHORT_NAMES
from server.models import FieldSpec


def demo_config() -> dict:
    html = (ROOT.parent / "frontend" / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="voice-form-config">(.*?)</script>', html, re.S)
    assert m, "config script not found in frontend/index.html"
    return json.loads(m.group(1))


def test_demo_config_matches_fields_py() -> None:
    page = [FieldSpec(id=f["selector"].lstrip("#"), **{k: v for k, v in f.items() if k != "selector"})
            for f in demo_config()["fields"]]
    ours = MOCK_ESHRAM_FIELDS
    assert [(f.id, f.type, f.label) for f in page] == [(f.id, f.type, f.label) for f in ours]
    for p, o in zip(page, ours):
        assert [x.value for x in p.options] == [x.value for x in o.options], p.id


def test_aadhaar_input_is_not_a_voice_field() -> None:
    assert "#aadhaar" not in [f["selector"] for f in demo_config()["fields"]]


def test_every_field_has_prompts_and_short_names_in_all_languages() -> None:
    for f in MOCK_ESHRAM_FIELDS:
        assert set(PROMPTS[f.id]) >= {"hi", "te", "ta"}, f.id
        assert set(SHORT_NAMES[f.id]) >= {"hi", "te", "ta"}, f.id
