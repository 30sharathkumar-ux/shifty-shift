from decimal import Decimal as D


def test_projection(client, account):
    h = account()

    def run(**kw):
        return client.post("/api/timeline", headers=h, json=kw)

    data = run(drop=35).json()
    points = data["points"]
    assert (
        len(points) == 30
        and D(points[6]["baseline"]) == 1300
        and D(points[6]["available"]) == 250
    )
    assert points[3]["bills"] == ["Rent"]
    delayed = run(payout_shift=7).json()
    assert delayed["first_gap"] == points[3]["day"]
    assert D(delayed["points"][6]["available"]) == -1700
    assert (
        D(run(extra=100, extra_on=7, days=7).json()["points"][6]["available"]) == -1800
    )
    assert run(extra_on=31).status_code == 422
    h = account("Asha")
    assert run().status_code == 422
