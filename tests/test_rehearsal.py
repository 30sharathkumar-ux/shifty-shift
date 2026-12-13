"""Independent checks in integer paise, without reusing the app's formula helpers."""

from decimal import Decimal

import pytest


def paise(value):
    return Decimal(value) * 100


@pytest.mark.parametrize(
    "worker,week,net,observed,change",
    [
        ("Ravi", 455000, 410000, 21, -35),
        ("Meera", 700000, 655000, 21, 0),
        ("Asha", 160000, 115000, 2, None),
    ],
)
def test_demo_figures(client, account, worker, week, net, observed, change):
    h = account(worker)
    data = client.get("/api/overview", headers=h).json()
    radar = data["radar"]
    recent = radar["recent"]
    assert paise(recent["gross"]) == week and paise(recent["net"]) == net
    assert paise(recent["household"]) == 30000 and paise(recent["work"]) == 45000
    assert sum(map(paise, recent["sources"].values())) == week
    assert sum(map(paise, recent["daily"].values())) == week
    assert radar["observed"] == observed
    if change is None:
        assert radar["change"] is None and data["plan"]["safe"] is None
        return
    assert Decimal(radar["change"]) == change
    assert paise(radar["baseline"]) == 100000
    assert paise(radar["average"]) == week // 7
    assert [paise(b["amount"]) for b in data["plan"]["due"]] == [400000, 120000]
    for key, expected in {
        "income": 300000,
        "essentials": 520000,
        "closing": 230000,
        "safe": 130000,
    }.items():
        assert paise(data["plan"][key]) == expected
    for drop in [0, 10, 35, 50, 90, 100]:
        reply = client.post("/api/scenario", headers=h, json={"drop": drop}).json()[
            "hypothetical"
        ]
        loss = 3000 * drop
        assert paise(reply["income"]) == 300000 - loss
        assert paise(reply["closing"]) == 230000 - loss
        assert paise(reply["safe"]) == 130000 - loss
    assert client.get("/api/overview", headers=h).json() == data


def test_rollback_and_reference(client, account):
    h = account()

    def post(path, **kw):
        return client.post("/api/" + path, headers=h, json={"confirm": True, **kw})

    post("consent", allowed=True)
    row = "day,source,amount,reference\n2025-01-01,Rides,10,R1"
    assert (
        post("import", csv_text=row + "\n2025-01-01,Missing,20,R2").status_code == 422
    )
    assert post("import", csv_text=row).json()["duplicates"] == 0
    assert (
        post("import", csv_text=row.replace("10,R1", "12,R1")).json()["duplicates"] == 1
    )
    assert (
        post(
            "import", csv_text="day,source,amount\n" + "2025-01-01,Rides,10\n" * 251
        ).status_code
        == 422
    )
    assert post("plan", cash=500, expected=100, reserve=50).is_success
    data = client.get("/api/overview", headers=h).json()
    assert paise(data["plan"]["safe"]) == -465000
