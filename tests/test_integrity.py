from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

from backend.models import today


def test_parallel_imports(client, account):
    h = account("Asha")
    assert client.post(
        "/api/consent", headers=h, json={"confirm": True, "allowed": True}
    ).is_success

    def send(_):
        r = client.post(
            "/api/import",
            headers=h,
            json={
                "confirm": True,
                "csv_text": "day,source,amount,reference\n2025-01-01,Local jobs,105,A77",
            },
        )
        assert r.is_success
        return len(r.json()["rows"])

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, range(2))) == [0, 1]
    data = client.get("/api/state", headers=h).json()
    assert len([x for x in data["entries"] if x["reference"] == "A77"]) == 1


def test_due_window_and_confirmations(client, account):
    h = account("Asha")

    def post(kind, delta, amount, freq="once"):
        e = {
            "kind": kind,
            "label": "Rent",
            "amount": amount,
            "frequency": freq,
            "day": str(today() + timedelta(days=delta)),
        }
        return client.post("/api/entry", headers=h, json={"entry": e, "confirm": True})

    for d in [-1, 0, 6, 7]:
        assert post("bill", d, 100).is_success
    assert post("bill", -7, 50, "weekly").is_success
    assert post("work", 0, 125).is_success
    assert (
        client.post(
            "/api/plan", headers=h, json={"cash": 0, "expected": 0, "confirm": False}
        ).status_code
        == 422
    )
    assert client.post(
        "/api/plan", headers=h, json={"cash": 0, "expected": 0, "confirm": True}
    ).is_success
    data = client.get("/api/overview", headers=h).json()
    assert Decimal(data["plan"]["safe"]) == -250
    assert Decimal(data["radar"]["recent"]["work"]) == 575
    assert len(data["plan"]["due"]) == 3


def test_ambiguous_and_missing(client, account):
    h = account("Asha")
    for q in [
        "spent 180 and earned 900",
        "what if income falls 135%",
        "what if income falls 5% or 20%",
        "budget",
        "pay rent this month",
    ]:
        result = client.post(
            "/api/ask", headers=h, json={"text": q, "language": "English"}
        ).json()
        assert "more details" in result["reply"]
        assert result["draft"] is None and result["scenario"] is None


def test_source_limit(client, account):
    names = [f"Client {i}" for i in range(20)]
    h = account(
        profile={"name": "Synthetic", "categories": ["Other"], "sources": names}
    )
    assert (
        client.post(
            "/api/source", headers=h, json={"name": "Overflow", "confirm": True}
        ).status_code
        == 422
    )
    assert len(client.get("/api/state", headers=h).json()["profile"]["sources"]) == 20
