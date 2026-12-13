def test_graph(client, account):
    h = account()

    def ask(q, l="English"):
        return client.post(
            "/api/ask", headers=h, json={"text": q, "language": l}
        ).json()

    assert "4100" in ask("net earnings")["reply"]
    assert "250" in ask("What if income falls 35%?")["reply"]
    assert (
        "ಮುಂದಿನ"
        in ask(
            "Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?", "Kannada"
        )["reply"]
    )
    assert ask("transfer 100")["tool"] == "clarify"
    from datetime import timedelta

    from backend.models import today

    for text, kind, value, offset in [
        ("Spent 180 on petrol yesterday", "work", "180", 1),
        ("Earned 900 from Delivery today", "income", "900", 0),
        ("ಇಂದು ಊಟಕ್ಕೆ 70 ಖರ್ಚು", "household", "70", 0),
    ]:
        d = ask(text)["draft"]
        assert (d["kind"], d["amount"], d["day"]) == (
            kind,
            value,
            str(today() - timedelta(days=offset)),
        )
    assert ask("spent on fuel")["draft"]["amount"] is None
    assert len(client.get("/api/state", headers=h).json()["entries"]) == 46
