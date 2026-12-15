"""Tests for Phase 10: /voice/audio STT endpoint validation and honest key handling."""

from decimal import Decimal

from app.core.config import Settings
from app.services import voice as voice_svc


def _ravi_headers(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    return {"Authorization": f"Bearer {ravi['access_token']}"}


def test_voice_audio_validation_and_unconfigured_503(client):
    headers = _ravi_headers(client)

    bad_ext = client.post(
        "/api/v1/voice/audio",
        headers=headers,
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 400

    empty_wav = client.post(
        "/api/v1/voice/audio",
        headers=headers,
        files={"file": ("clip.wav", b"", "audio/wav")},
    )
    assert empty_wav.status_code == 400

    oversized = client.post(
        "/api/v1/voice/audio",
        headers=headers,
        files={"file": ("big.wav", b"a" * (10 * 1024 * 1024 + 10), "audio/wav")},
    )
    assert oversized.status_code == 413

    unconfigured = client.post(
        "/api/v1/voice/audio",
        headers=headers,
        data={"language_hint": "kn"},
        files={"file": ("clip.wav", b"RIFFfakewavbytes", "audio/wav")},
    )
    assert unconfigured.status_code == 503
    assert "SARVAM_API_KEY" in unconfigured.json()["detail"]


def test_voice_audio_sarvam_configured_routes_through_confirmation_copilot(client, monkeypatch):
    headers = _ravi_headers(client)

    monkeypatch.setattr(
        voice_svc,
        "get_settings",
        lambda: Settings(speech_provider="sarvam", sarvam_api_key="test-sarvam-key"),
    )

    seen_mimes = []

    class FakeResp:
        status_code = 200

        def json(self):
            return {
                "transcript": "I earned 1200 from delivery today and spent 250 on petrol",
                "language_code": "en-IN",
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            files = kwargs.get("files") or {}
            if "file" in files:
                seen_mimes.append(files["file"][2])
            return FakeResp()

    monkeypatch.setattr(voice_svc.httpx, "Client", FakeClient)

    before_count = len(client.get("/api/v1/earnings", headers=headers).json())
    res = client.post(
        "/api/v1/voice/audio",
        headers=headers,
        data={"language_hint": "en"},
        files={"file": ("shift.webm", b"RIFFfakewebmbytes", "audio/webm;codecs=opus")},
    )
    assert res.status_code == 200
    assert seen_mimes[0] == "audio/webm"
    body = res.json()
    assert body["stt_provider_mode"] == "sarvam_configured"
    assert "1200" in body["transcript_text"]
    assert body["copilot_response"]["requires_confirmation"] is True
    assert Decimal(body["copilot_response"]["proposed_earnings"][0]["gross_amount"]) == Decimal("1200.00")

    # Ensure unconfirmed audio utterance did not persist directly into ledger
    after_count = len(client.get("/api/v1/earnings", headers=headers).json())
    assert after_count == before_count


def test_voice_audio_empty_transcript_returns_friendly_retry(client, monkeypatch):
    headers = _ravi_headers(client)

    monkeypatch.setattr(
        voice_svc,
        "get_settings",
        lambda: Settings(speech_provider="sarvam", sarvam_api_key="test-sarvam-key"),
    )

    class EmptyResp:
        status_code = 200

        def json(self):
            return {"transcript": "   ", "language_code": "en-IN"}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return EmptyResp()

    monkeypatch.setattr(voice_svc.httpx, "Client", FakeClient)

    res = client.post(
        "/api/v1/voice/audio",
        headers=headers,
        data={"language_hint": "en"},
        files={"file": ("quiet.wav", b"RIFFfakewavbytes", "audio/wav")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["transcript_text"] == ""
    assert "closer to your mic" in body["copilot_response"]["reply_text"]
