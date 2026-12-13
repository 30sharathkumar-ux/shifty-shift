from datetime import datetime

from backend import briefings, db
from backend.models import today


def test_schedule(client, account):
    a, b = account(), account()

    def get(h):
        return client.get("/api/briefings", headers=h).json()["items"]

    def switch(v):
        assert client.post(
            "/api/briefings", headers=a, json={"confirm": True, "cadence": v}
        ).is_success

    assert not get(a)
    switch("twice")
    with db.connect() as c:
        w = c.execute(
            "select id from workers where token_hash=%s",
            (db.digest(a["Authorization"][7:]),),
        ).fetchone()["id"]
        for hour in (8, 8, 20, 21):
            briefings.deliver(
                c, w, datetime.combine(today(), datetime.min.time()).replace(hour=hour)
            )
    assert len(get(a)) == 2 and not get(b)
    assert "35.0%" in str(get(a))
    switch("off")
    assert not get(a)
