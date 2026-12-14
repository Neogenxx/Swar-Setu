from __future__ import annotations

from fastapi.testclient import TestClient

from server.bhashini import BhashiniError
from server.bhashini.client import MockBhashiniClient

FIELDS = [
    {"id": "mobile", "type": "phone", "label": "Mobile number"},
    {"id": "gender", "type": "dropdown", "label": "Gender", "options": ["Male", "Female", "Transgender"]},
]


def start(api: TestClient) -> str:
    r = api.post("/api/sessions", json={"fields": FIELDS, "region": "hi"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["consent"]["text"] and body["consent"]["audio"]
    return body["session_id"]


def test_health_names_provider(api: TestClient) -> None:
    assert api.get("/health").json() == {"ok": True, "provider": "mock"}


def test_front_end_origin_may_call_the_api(api: TestClient) -> None:
    """The page lives on another site (the static front-end), so CORS must allow it, and only it."""
    allowed = {"Origin": "http://localhost:5500", "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "content-type"}
    r = api.options("/api/sessions", headers=allowed)
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5500"
    other = api.options("/api/sessions", headers={**allowed, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_api_does_not_serve_the_page(api: TestClient) -> None:
    assert api.get("/demo/").status_code == 404


def test_full_session(api: TestClient, speech: MockBhashiniClient, wav: str) -> None:
    sid = start(api)
    base = f"/api/sessions/{sid}"

    det = api.post(f"{base}/detect", json={"audio": wav}).json()
    assert det["language"] == "hi" and det["confirm"]["audio"]

    speech.queue_transcripts("हाँ जी")
    assert api.post(f"{base}/yesno?language=hi", json={"audio": wav}).json()["answer"] == "yes"
    assert api.post(f"{base}/language", json={"language": "hi"}).status_code == 200

    prompt = api.post(f"{base}/fields/mobile/prompt").json()
    assert "मोबाइल" in prompt["text"]

    speech.queue_transcripts("मेरा नंबर नौ आठ सात छह पांच चार तीन दो एक शून्य है")
    ans = api.post(f"{base}/fields/mobile/answer", json={"audio": wav}).json()
    assert ans["status"] == "filled" and ans["value"] == "9876543210"

    # gender: not understood twice -> re-ask once, then skip
    speech.queue_transcripts("पता नहीं", "हम्म")
    assert api.post(f"{base}/fields/gender/answer", json={"audio": wav}).json()["status"] == "reask"
    assert api.post(f"{base}/fields/gender/answer", json={"audio": wav}).json()["status"] == "skip"

    rb = api.post(f"{base}/readback", json={"values": {"mobile": "9876543210", "gender": ""}}).json()
    assert [i["field_id"] for i in rb["items"]] == ["mobile", "gender"]
    assert len(rb["speech"]) == 3  # intro, one answer, confirm question
    assert "9 8 7 6 5 4 3 2 1 0" in rb["speech"][1]["text"]

    speech.queue_transcripts("मोबाइल नंबर बदलना है")
    change = api.post(f"{base}/readback/answer", json={"audio": wav}).json()
    assert change == {**change, "status": "change", "field_id": "mobile"}

    speech.queue_transcripts("सब सही है")
    assert api.post(f"{base}/readback/answer", json={"audio": wav}).json()["status"] == "confirmed"

    assert api.delete(base).status_code == 200
    assert api.post(f"{base}/detect", json={"audio": wav}).status_code == 404


def test_silence_counts_as_a_failed_attempt(api: TestClient) -> None:
    base = f"/api/sessions/{start(api)}"
    assert api.post(f"{base}/fields/mobile/answer", json={"audio": None}).json()["status"] == "reask"
    assert api.post(f"{base}/fields/mobile/answer", json={}).json()["status"] == "skip"


def test_aadhaar_can_never_be_a_voice_field(api: TestClient) -> None:
    bad = [{"id": "aadhaar", "type": "text", "label": "Aadhaar number"}]
    assert api.post("/api/sessions", json={"fields": bad}).status_code == 422
    for field in (
        {"id": "uid", "type": "text", "label": "Identity"},
        {"id": "field7", "type": "text", "label": "Aadhar no."},
        {"id": "field8", "type": "text", "label": "आधार नंबर"},
    ):
        assert api.post("/api/sessions", json={"fields": [field]}).status_code == 422, field
    ok = [{"id": "full_name", "type": "name", "label": "Full name (as in Aadhaar)"}]
    assert api.post("/api/sessions", json={"fields": ok}).status_code == 200


def test_rejects_non_wav_audio(api: TestClient) -> None:
    base = f"/api/sessions/{start(api)}"
    r = api.post(f"{base}/fields/mobile/answer", json={"audio": "bm90IGEgd2F2IGZpbGUgYXQgYWxs"})
    assert r.status_code == 422


def test_language_must_be_offered(api: TestClient) -> None:
    r = api.post("/api/sessions", json={"fields": FIELDS, "languages": ["hi"]})
    base = f"/api/sessions/{r.json()['session_id']}"
    assert api.post(f"{base}/language", json={"language": "ta"}).status_code == 400


def test_provider_down_says_so_in_user_language(api: TestClient, speech: MockBhashiniClient, wav: str) -> None:
    base = f"/api/sessions/{start(api)}"
    api.post(f"{base}/language", json={"language": "ta"})

    async def down(*_: object) -> str:
        raise BhashiniError("timeout")

    speech.asr = down  # type: ignore[method-assign]
    r = api.post(f"{base}/fields/mobile/answer", json={"audio": wav})
    assert r.status_code == 503
    assert r.json()["error"] == "bhashini_unavailable"
    assert "மன்னிக்கவும்" in r.json()["speech"]["text"]  # Tamil
