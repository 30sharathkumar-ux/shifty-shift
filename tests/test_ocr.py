import base64
from pathlib import Path

from backend.ocr import parse


def test_fields():
    assert parse("Rides\nEarnings INR 1,200\n2026-01-05", ["Rides"]).source == "Rides"
    assert parse("Total 100\nTotal 200", []).amount is None


def test_scan(client, account):
    h = account()

    def post(path, **kw):
        return client.post("/api/" + path, headers=h, json={"confirm": True, **kw})

    assert post("ocr", image="aaaa").status_code == 422
    raw = base64.b64encode(Path("demo/receipt.png").read_bytes()).decode()
    r = post("ocr", image=raw).json()
    assert r["draft"]["amount"] == "180.00" and r["draft"]["label"] == "Fuel", r
    assert len(client.get("/api/state", headers=h).json()["entries"]) == 46
    assert post(
        "entry",
        entry={
            **r["draft"],
            "kind": "income",
            "source": "Delivery",
            "reference": "receipt-123",
        },
        scan=r["fingerprint"],
    ).is_success
    assert post("entry", entry=r["draft"], scan=r["fingerprint"]).status_code == 409
