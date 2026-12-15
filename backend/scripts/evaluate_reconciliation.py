"""Offline pairwise regression benchmark for the production scoring function."""
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from uuid import UUID

from app.services.matching import Facts, score

OUTPUT = Path(__file__).resolve().parents[2] / "docs" / "fixtures" / "reconciliation-v1-results.json"


def pairs(n=100):
    """Fixed fictional templates. Ground truth is independent of scoring decisions."""
    for i in range(n):
        now = datetime(2026, 11, 1, 9, tzinfo=timezone.utc) + timedelta(hours=i)
        base = Facts("payout_receipt", "credit", "INR", Decimal("850.00"), now,
                     ref=f"DEMO{i:07d}", account=f"fiction-{i}", mask="****1234",
                     merchant="quickbite", purpose="payout", origin="bank_statement-v2")
        yield "same deposit", True, base, replace(base, origin="aa_fixture-v2")
        yield "late alert", True, base, replace(base, occurred=now + timedelta(minutes=5))
        yield "hidden identifiers", True, base, replace(base, ref=None, account=None, mask=None,
                                                        merchant="", origin="sms-v1")
        yield "independent equal payout", False, base, replace(base, ref=f"OTHER{i:06d}")
        yield "another account, same mask", False, base, replace(base, account="another")
        yield "reused reference another amount", False, base, replace(base, amount=Decimal("850.01"))
        yield "reused reference another day", False, base, replace(base, occurred=now + timedelta(days=20))
        yield "unrelated same day", False, base, replace(base, ref=None, account=None, merchant="")
        yield "different named platform", False, base, replace(base, merchant="other")
        yield "ordinary income", False, base, replace(base, purpose="other_income")
        for kind in ("refund", "reversal", "transfer", "loan_proceeds", "earning"):
            yield kind, False, base, replace(base, kind=kind)
        earning = replace(base, kind="earning", purpose=None, source=UUID(int=i+1),
                          components=(Decimal("5"), Decimal("3"), Decimal("1")))
        yield "CSV without reference", True, earning, replace(earning, ref=None, origin="csv-v2")
        yield "different deductions", False, earning, replace(earning, components=(5, 3, 0))
        yield "different earning source", False, earning, replace(earning, source=UUID(int=i+2))
        yield "late missing reference", True, base, replace(base, ref=None, occurred=now + timedelta(days=3))


def benchmark():
    cases = list(pairs())
    times = []
    for _ in range(11):
        start = perf_counter_ns()
        outcomes = [score(left, right) for _, _, left, right in cases]
        times.append((perf_counter_ns() - start) / 1e6)
    counts = Counter()
    templates = {}
    for (case, same, _, _), result in zip(cases, outcomes, strict=True):
        method = result.method if result else "blocked"
        counts[method] += 1
        counts["true_pairs"] += int(same)
        counts["automatically_correct"] += int(same and method == "exact")
        counts["false_merges"] += int(not same and method == "exact")
        counts["true_pairs_linkable"] += int(same and method in ("exact", "review"))
        templates.setdefault(case, {"same_event": same, "outcomes": Counter()})["outcomes"][method] += 1
    return {
        "version": 1, "pairs": len(cases), "counts": counts, "templates": templates,
        "automatic_precision": counts["automatically_correct"] / counts["exact"],
        "automatic_recall": counts["automatically_correct"] / counts["true_pairs"],
        "review_inclusive_recall": counts["true_pairs_linkable"] / counts["true_pairs"],
        "median_ms_per_batch": round(median(times[1:]), 3),
    }


if __name__ == "__main__":
    report = benchmark()
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print({k: v for k, v in report.items() if k != "templates"})
