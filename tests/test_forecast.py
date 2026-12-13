from decimal import Decimal as D


def test_backtest(client, account):
    def forecast(name):
        return client.get("/api/overview", headers=account(name)).json()["forecast"]

    r = forecast("Ravi")
    assert list(map(D, r["weeks"])) == [7000, 7000, 4550]
    assert D(r["mean_error"]) == 2450 and r["holdouts"] == 1
    assert D(r["estimate"]) == 5775
    assert (D(r["low"]), D(r["high"])) == (3325, 8225)
    m = forecast("Meera")
    assert D(m["estimate"]) == 7000 and D(m["mean_error"]) == 0
    assert forecast("Asha")["estimate"] is None
