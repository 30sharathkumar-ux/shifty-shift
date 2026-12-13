import pytest


def test_scan(client, account):
    h = account()

    def scan(text):
        return client.post("/api/scan", json={"text": text}, headers=h).json()

    assert len(scan("Pay ₹10 to unblock account immediately")["indicators"]) == 3
    assert scan("See you tomorrow")["indicators"] == []
    assert "cannot verify" in scan("Hello")["guidance"]


@pytest.mark.parametrize("fail", [True, False])
def test_mock(client, account, fail):
    a, b = account(), account("Asha")
    p = client.post(
        "/api/payout", headers=a, json={"confirm": True, "fail": fail}
    ).json()
    assert p["status"] == "requested" and p["mode"] == "Demo simulation"
    ref = p["reference"]
    assert client.get("/api/payout/" + ref, headers=b).status_code == 404
    end = "failed" if fail else "success"
    for stage in ["approved", "initiated", end, end]:
        assert (
            client.post(
                "/api/advance", headers=a, json={"confirm": True, "reference": ref}
            ).json()["status"]
            == stage
        )
    assert len(client.get("/api/state", headers=a).json()["entries"]) == 46
