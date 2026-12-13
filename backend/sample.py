from datetime import timedelta

from .db import save
from .models import Entry, Profile, today


def profile(name):
    categories, sources = {
        "Ravi": (["Delivery", "Driver"], ["Delivery", "Rides"]),
        "Meera": (["Freelancer"], ["Studio", "Direct"]),
        "Asha": (["Home service"], ["Local jobs"]),
    }[name]
    return Profile(name=name, categories=categories, sources=sources)


def seed(c, w, name):
    now = today()
    sources = profile(name).sources

    def insert(**fields):
        save(c, w, Entry(**fields), "synthetic")

    for i in range(2 if name == "Asha" else 21):
        total = 650 if name == "Ravi" and i < 7 else 1000
        for j, source in enumerate(sources):
            insert(
                kind="income",
                label="Shift",
                source=source,
                amount=total - 200 if not j else 200,
                day=now - timedelta(days=i),
            )
    insert(
        kind="work", label="Fuel" if name == "Ravi" else "Tools", amount=450, day=now
    )
    insert(kind="household", label="Food", amount=300, day=now)
    if name != "Asha":
        insert(
            kind="bill",
            label="Rent",
            amount=4000,
            frequency="monthly",
            day=now + timedelta(days=3),
        )
        insert(kind="bill", label="EMI", amount=1200, day=now + timedelta(days=6))
        c.execute(
            "update workers set cash=4500,expected=3000,reserve=1000 where id=%s", (w,)
        )
