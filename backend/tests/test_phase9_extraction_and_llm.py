"""Tests for Step 2: Receipt/screenshot extraction, confidence scores, duplicate detection, and LLM adapter."""

from decimal import Decimal
from io import BytesIO

from PIL import Image


def test_receipt_and_earnings_screenshot_extraction_with_confidence(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    # 1. Petrol receipt extraction
    rec_resp = client.post(
        "/api/v1/extract/document",
        headers=headers,
        data={
            "document_type": "receipt",
            "document_text": "HPCL Petrol Station - Fuel Total ₹350.00 Date: 2026-12-13",
        },
    )
    assert rec_resp.status_code == 200
    rec = rec_resp.json()
    assert rec["requires_review"] is True
    assert len(rec["items"]) == 1
    assert rec["items"][0]["item_kind"] == "expense"
    assert rec["items"][0]["confidence_score"] >= 0.85
    assert rec["proposed_expenses"][0]["category"] == "Fuel"
    assert rec["proposed_expenses"][0]["expense_type"] == "work_related"
    assert Decimal(rec["proposed_expenses"][0]["amount"]) == Decimal("350.00")

    # Also verify "INR 350.00 2026-12-10" does not confuse trailing date digits for amount
    inr_resp = client.post(
        "/api/v1/extract/document",
        headers=headers,
        data={
            "document_type": "receipt",
            "document_text": "HP Petrol Pump INR 350.00 2026-12-10",
        },
    )
    assert inr_resp.status_code == 200
    assert Decimal(inr_resp.json()["estimated_total_amount"]) == Decimal("350.00")

    # 2. Earnings screenshot text extraction
    earn_resp = client.post(
        "/api/v1/extract/document",
        headers=headers,
        data={
            "document_type": "earnings_screenshot",
            "document_text": (
                "QuickBite Delivery Weekly Payout: Gross ₹1,250.00, Bonus ₹150.00, "
                "Tips ₹40.00, Platform Fee ₹65.00 Date: 2026-12-12"
            ),
        },
    )
    assert earn_resp.status_code == 200
    earn = earn_resp.json()
    assert earn["items"][0]["item_kind"] == "earning"
    assert earn["items"][0]["confidence_score"] >= 0.85
    pe = earn["proposed_earnings"][0]
    assert pe["source_name"] == "QuickBite Delivery"
    assert Decimal(pe["gross_amount"]) == Decimal("1250.00")
    assert Decimal(pe["incentive_amount"]) == Decimal("150.00")
    assert Decimal(pe["tip_amount"]) == Decimal("40.00")
    assert Decimal(pe["deduction_amount"]) == Decimal("65.00")

    # Confirm & save the extracted receipt, then re-extract -> duplicate flagged!
    confirm = client.post(
        "/api/v1/copilot/confirm-entries",
        headers=headers,
        json={"confirmed": True, "earnings": [], "expenses": rec["proposed_expenses"]},
    )
    assert confirm.status_code == 201

    rec_dup = client.post(
        "/api/v1/extract/document",
        headers=headers,
        data={
            "document_type": "receipt",
            "document_text": "HPCL Petrol Station - Fuel Total ₹350.00 Date: 2026-12-13",
        },
    ).json()
    assert rec_dup["items"][0]["potential_duplicate"] is True
    assert rec_dup["items"][0]["duplicate_reason"] is not None


def test_raw_image_upload_without_vision_key_returns_honest_503_and_rejects_bad_types(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    # Unsupported extension rejected
    bad_file = client.post(
        "/api/v1/extract/document",
        headers=headers,
        data={"document_type": "receipt"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_file.status_code == 400

    # Binary image without Vision API key returns 503 rather than inventing figures
    image = BytesIO()
    Image.new("RGB", (12, 12)).save(image, format="JPEG")
    no_key_img = client.post(
        "/api/v1/extract/document",
        headers=headers,
        data={"document_type": "receipt", "allow_external_processing": "true"},
        files={"file": ("receipt.jpg", image.getvalue(), "image/jpeg")},
    )
    assert no_key_img.status_code == 503
    assert "GEMINI_API_KEY" in no_key_img.json()["detail"]


def test_llm_adapter_falls_back_cleanly_when_unconfigured(monkeypatch):
    from app.services import llm_adapter

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    # Clear lru_cache on get_settings if needed
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        assert llm_adapter.resolve_active_llm_provider() == "deterministic_fallback"
        res, used = llm_adapter.call_llm_json(system_prompt="test", user_prompt="test")
        assert res is None
        assert used == "deterministic_fallback"
    finally:
        get_settings.cache_clear()
