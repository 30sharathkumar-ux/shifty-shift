from backend import db


def test_recovery(client, account):
    h = account()
    with db.connect() as c:
        data = c.execute(
            "select profile from workers where token_hash=%s",
            (db.digest(h["Authorization"][7:]),),
        ).fetchone()["profile"]
        assert "sealed" in data and "Ravi" not in str(data)

    def post(path, **data):
        return client.post("/api/" + path, json={"confirm": True, **data}, headers=h)

    assert post("logout").status_code == 409
    old = post("recovery").json()["code"]
    code = post("recovery").json()["code"]
    assert post("recover", code=old).status_code == 401
    assert post("logout").is_success
    assert client.get("/api/state", headers=h).status_code == 401
    new = post("recover", code=code).json()["token"]
    assert post("recover", code=code).status_code == 401
    h["Authorization"] = "Bearer " + new
    assert client.get("/api/state", headers=h).json()["profile"]["name"] == "Ravi"
