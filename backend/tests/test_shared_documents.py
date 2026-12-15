from io import BytesIO

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.services import ingestion
from test_ingestion import JOBS, db_session, runner, submit
from test_ledger_contracts import API, CANDIDATES, TRANSACTIONS, decide, setup_worker

EXTRACT = API + "/extract/document"
STATEMENT = """Delivery platform statement
Earned date: 2026-12-10
Base earnings: INR 1000.00
Incentives: INR 75.00
Bonuses: INR 20.00
Tips: INR 12.50
Deductions: INR 35.00
Expected payout: INR 1072.50
Expected payout date: 2026-12-17"""


def text_pdf(text):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    stream = DecodedStreamObject()
    lines = "".join(f"({line}) Tj T*\n" for line in text.splitlines())
    stream.set_data(f"BT /F1 12 Tf 16 TL 40 750 Td\n{lines}ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_pdf_settlement_review_and_replay(client, runner):
    headers, source, conn = setup_worker(client)
    response = client.post(EXTRACT, headers=headers, data={"document_type": "settlement"},
                           files={"file": ("statement.pdf", text_pdf(STATEMENT), "application/pdf")})
    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["raw_extracted_text"] == ""
    assert preview["requires_review"]
    assert preview["settlement"]["bonuses"] == "20.00"
    assert preview["settlement"]["expected_payout"] == "1072.50"
    earning, = preview["proposed_earnings"]
    assert earning["incentive_amount"] == "95.00"
    payload = {
        "kind": "document", "connection_id": conn["id"], "document_id": preview["document_id"],
        "source_id": source["id"], "amount": earning["gross_amount"], "occurred_at": earning["earned_at"],
        "confidence": "0.80",
        **{key: earning[key] for key in ("incentive_amount", "tip_amount", "deduction_amount")},
        "settlement": {"bonus_amount": "20.00", "expected_payout": "1072.50",
                       "expected_payout_at": preview["settlement"]["expected_payout_at"]},
    }
    submit(client, headers, JOBS, payload)
    submit(client, headers, JOBS, payload, "retry")
    ingestion.drain(runner)
    candidate, = client.get(CANDIDATES, headers=headers).json()
    assert candidate["breakdown"]["settlement"]["bonus_amount"] == "20.00"
    assert float(candidate["confidence"]) == 0.8
    assert client.get(API + "/earnings", headers=headers).json() == []
    decide(client, headers, candidate)
    transaction, = client.get(TRANSACTIONS, headers=headers).json()
    assert transaction["economic_type"] == "earning"
    assert transaction["received_at"] is None
    posted, = client.get(API + "/earnings", headers=headers).json()
    assert posted["payout_at"] is not None
    assert posted["gross_amount"] == "1000.00"
    submit(client, headers, JOBS, {
        "kind": "message", "connection_id": conn["id"],
        "text": "Payout received INR 1072.50 on 2026-12-17",
    }, "payment")
    ingestion.drain(runner)
    candidates = client.get(CANDIDATES, headers=headers).json()
    receipt, = [row for row in candidates if row["economic_type"] == "payout_receipt"]
    decide(client, headers, receipt)
    events = client.get(TRANSACTIONS, headers=headers).json()
    actual, = [event for event in events if event["economic_type"] == "payout_receipt"]
    assert actual["received_at"] is not None
    assert client.get(API + "/earnings", headers=headers).json() == [posted]


def test_partial_or_inconsistent_settlement_requires_correction(client):
    headers, _, _ = setup_worker(client)
    for text in ("Expected payout: INR 1072.50", STATEMENT.replace("1072.50", "1200.00")):
        result = client.post(EXTRACT, headers=headers, data={"document_text": text}).json()
        assert result["document_type"] == "settlement"
        assert result["requires_review"] and not result["proposed_earnings"]


def test_file_validation_consent_and_low_confidence(client, monkeypatch):
    headers, _, _ = setup_worker(client)
    calls = []

    def vision(**kwargs):
        calls.append(kwargs)
        return {"raw_text": STATEMENT}, "fake_vision"

    monkeypatch.setattr("app.services.document_extractor.call_llm_json", vision)
    for mime, content, expected in [
        ("image/jpeg", b"not a jpeg", 422),
        ("application/pdf", b"%PDF-1.7\ninvalid", 422),
        ("application/pdf", b"x" * (4 * 1024 * 1024 + 1), 413),
        ("application/pdf", text_pdf("OTP: 123456"), 422),
        ("image/svg+xml", b"<svg/>", 400),
    ]:
        response = client.post(EXTRACT, headers=headers, files={"file": ("document.jpg", content, mime)})
        assert response.status_code == expected
    image = BytesIO()
    Image.new("RGB", (16, 16)).save(image, format="PNG")
    files = {"file": ("fixture.png", image.getvalue(), "image/png")}
    response = client.post(EXTRACT, headers=headers, files=files)
    assert response.status_code == 403 and not calls
    response = client.post(EXTRACT, headers=headers, files=files, data={
        "document_type": "settlement", "allow_external_processing": "true",
    })
    assert response.status_code == 200 and len(calls) == 1
    assert response.json()["items"][0]["confidence_score"] < 0.8
    assert response.json()["items"][0]["earning"]["is_ambiguous"]
