from datetime import timedelta
from decimal import Decimal as D

from .finance import totals
from .models import Model, State


class Forecast(Model):
    weeks: list[D]
    estimate: D | None = None
    low: D | None = None
    high: D | None = None
    mean_error: D | None = None
    holdouts: int = 0


def predict(s: State) -> Forecast:
    # Require a complete contiguous suffix. Missing days are not zero-income days.
    recorded = {e.day for e in s.entries if e.kind == "income"}
    weeks = []
    for w in range(8):
        end = s.today - timedelta(days=7 * w)
        if any(end - timedelta(days=i) not in recorded for i in range(7)):
            break
        weeks.insert(0, totals(s.entries, end).gross)
    if len(weeks) < 3:
        return Forecast(weeks=weeks)
    estimate = weeks[0]
    errors = []
    for i, x in enumerate(weeks[1:], 1):
        if i >= 2:
            errors.append(abs(estimate - x))
        estimate = (estimate + x) / 2
    margin = max(errors)
    return Forecast(
        weeks=weeks,
        estimate=estimate,
        low=max(D(0), estimate - margin),
        high=estimate + margin,
        mean_error=sum(errors) / len(errors),
        holdouts=len(errors),
    )
