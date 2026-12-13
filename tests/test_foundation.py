def test_isolation(client, account):
    a, b = (
        account(),
        account(profile={"name": "New", "categories": ["Driver"], "sources": ["Jobs"]}),
    )

    def read(h):
        return client.get("/api/state", headers=h).json()

    assert len(read(a)["entries"]) == 46 and read(b)["entries"] == []
    assert client.get("/api/state").status_code == 401
    e = {
        "kind": "income",
        "amount": "150",
        "source": "Rides",
        "label": "Shift",
        "day": read(a)["today"],
    }

    def post(**kw):
        return client.post(
            "/api/entry", headers=b, json={"entry": {**e, **kw}, "confirm": True}
        ).status_code

    assert post() == 422
    assert client.post(
        "/api/source", headers=b, json={"name": "Rides", "confirm": True}
    ).is_success
    assert (
        post() == 200 and len(read(b)["entries"]) == 1 and len(read(a)["entries"]) == 46
    )
    for bad in [
        {"amount": -1},
        {"amount": "1.009"},
        {"currency": "USD"},
        {"worker": "other"},
        {"deduction": 200},
        {"day": "2099-01-01"},
    ]:
        assert post(**bad) == 422
    assert (
        client.post("/api/delete", headers=a, json={"confirm": False}).status_code
        == 422
    )
    assert client.post("/api/delete", headers=a, json={"confirm": True}).is_success
    assert client.get("/api/state", headers=a).status_code == 401
