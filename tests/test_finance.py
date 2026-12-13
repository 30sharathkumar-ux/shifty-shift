from datetime import date
from decimal import Decimal as D

from backend.finance import budget, due_on, totals
from backend.models import Entry, State, today


def test_net():
    def item(kind, amount, **kw):
        return Entry(kind=kind, label="Test", day=today(), amount=amount, **kw)

    t = totals(
        [
            item("income", "900.25", source="Ride", tips=10, bonus=30, deduction=50),
            item("work", 180),
            item("household", 70),
        ],
        today(),
    )
    assert (t.gross, t.net, t.household) == (D("940.25"), D("710.25"), 70)
    assert totals([], today()).net == 0
    assert totals([item("work", 1)], today()).net == -1
    assert due_on(
        Entry(
            kind="bill", day="2024-01-31", label="Rent", amount=100, frequency="monthly"
        ),
        date(2024, 2, 29),
    )


def test_budget(account, client):
    def read(name):
        return State(**client.get("/api/state", headers=account(name)).json())

    s = read("Ravi")
    t = totals(s.entries, s.today)
    assert t.sources == {"Delivery": 3150, "Rides": 1400} and t.net == 4100
    assert budget(s).safe == 1300 and budget(s).closing == 2300
    s.plan.cash = 0
    assert budget(s).safe == -3200 and budget(read("Asha")).safe is None


def test_import(client, account):
    h = account()

    def post(path, **kw):
        return client.post("/api/" + path, headers=h, json=kw)

    csv = "day,source,amount\n2025-01-02,Rides,50\n2025-01-02,Rides,50.00"
    assert post("preview", csv_text=csv).status_code == 403
    post("consent", allowed=True, confirm=True)
    assert post("preview", csv_text=csv).json()["duplicates"] == 1
    assert post("import", csv_text=csv).status_code == 422
    for expected in (1, 2):
        assert (
            post("import", csv_text=csv, confirm=True).json()["duplicates"] == expected
        )
    assert post("preview", csv_text=csv + "\ninvalid").status_code == 422
    post("consent", allowed=False, confirm=True)
    assert post("import", csv_text=csv, confirm=True).status_code == 403
