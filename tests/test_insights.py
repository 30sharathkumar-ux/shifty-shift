import pytest
from pydantic import ValidationError

from backend.insights import Scenario, radar, simulate
from backend.models import State


@pytest.mark.parametrize(
    "name,alert,change",
    [("Ravi", True, -35), ("Meera", False, 0), ("Asha", False, None)],
)
def test_radar(client, account, name, alert, change):
    data = client.get("/api/overview", headers=account(name)).json()
    s = State(**data["state"])
    r = radar(s)
    assert r.alert == alert and r.change == change
    assert not radar(s, 36).alert
    for e in s.entries:
        e.amount = 0
    assert radar(s).change is None


def test_simulate(client, account):
    s = State(**client.get("/api/state", headers=account()).json())
    for kw, expected in [
        ({}, 1300),
        ({"drop": 35}, 250),
        ({"days": 7}, -1700),
        ({"fixed": 300, "delay": 100, "extra": 200, "reserve": 0}, 1700),
        ({"drop": 100, "delay": 200}, -1700),
    ]:
        p = simulate(s, Scenario(**kw))
        assert p.hypothetical.safe == expected and p.baseline.safe == 1300
    for bad in [{"days": 8}, {"drop": 101}, {"extra": -1}]:
        with pytest.raises(ValidationError):
            Scenario(**bad)
