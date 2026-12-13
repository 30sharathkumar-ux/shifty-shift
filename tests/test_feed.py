from decimal import Decimal


def test_feed(client, account):
    a, b = account(), account()

    def enable(h, on=True):
        return client.post(
            "/api/feed/permission", headers=h, json={"confirm": True, "enabled": on}
        ).json()

    def save(h, rev):
        return client.post(
            "/api/feed/accept", headers=h, json={"confirm": True, "revision": rev}
        )

    assert client.get("/api/feed", headers=a).json()["pending"] == []
    rev = enable(a)["revision"]
    enable(b)
    assert save(b, rev).status_code == 409
    enable(a, False)
    assert save(a, rev).status_code == 403
    rev = enable(a)["revision"]
    assert save(a, rev).is_success
    assert save(a, rev).status_code == 409
    assert not client.get("/api/feed", headers=a).json()["pending"]
    enable(a, False)
    for h, net in [(a, 4510), (b, 4100)]:
        data = client.get("/api/overview", headers=h).json()
        assert Decimal(data["radar"]["recent"]["net"]) == net
