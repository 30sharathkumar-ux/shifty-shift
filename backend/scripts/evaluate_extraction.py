"""Offline Phase 08 evaluation. No network, production database or worker feedback."""
from base64 import urlsafe_b64encode
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
from time import perf_counter_ns
from types import SimpleNamespace
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.integrations.account_aggregator import DepositGrant, MockDepositProvider, collect_deposits
from app.integrations.gmail import GmailAPI
from app.models.ledger_backfill_v1 import KOLKATA
from app.models.tables import IncomeSource, Worker, utcnow
from app.schemas.jobs import SelectedCsv, SelectedDocument, SelectedMessage, SelectedSms
from app.schemas.ledger import SettlementDetails
from app.services.bank_statements import bank_event, preview
from app.services.document_extractor import extract_document_transactions
from app.services.financial_extraction import normalize, suggest
from app.services.selections import selected_events

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "demo_data" / "extraction-v1.json"
CONNECTION = UUID(int=8)
DAY = date(2026, 12, 9)


def local_sms(rows):
    """Run real mobile parser once. Exclude Node startup and IPC from timings."""
    source = """
    import {parseBankAlert, approvedSelection} from './src/ingestion/bankAlerts.ts';
    import {readFileSync} from 'node:fs';
    const inputs = JSON.parse(readFileSync(0, 'utf8'));
    console.log(JSON.stringify(inputs.map(text => {
      const start = performance.now();
      const result = parseBankAlert(text);
      return [result.ok ? approvedSelection(result.alert, '') : null, performance.now() - start];
    })));
    """
    inputs = [row["input"] for row in rows if row["source"] == "sms"]
    result = subprocess.run(["node", "--input-type=module", "-e", source], cwd=ROOT / "mobile",
                            input=json.dumps(inputs), capture_output=True, text=True, check=True, timeout=20)
    return dict(zip(inputs, json.loads(result.stdout), strict=True))


class Mail(GmailAPI):
    """Supply fixture metadata and body directly to the existing allowlisted Gmail parser."""
    def __init__(self, body):
        super().__init__(SimpleNamespace(gmail_sender="fixture@example.invalid", gmail_label_id="fiction",
                                         gmail_test_account="test@example.invalid"), None)
        self.body = body.encode()

    def get(self, *args, **kwargs):
        kind = "payout" if self.body.startswith(b"Payout") else "fuel"
        return {"labelIds": ["fiction"], "payload": {
            "headers": [{"name": "From", "value": self.settings.gmail_sender},
                        {"name": "Subject", "value": f"ShiftShield fixture {kind} receipt"}],
            "mimeType": "text/plain", "body": {"size": len(self.body), "data": urlsafe_b64encode(self.body).decode()},
        }}


def parse(db, worker, source, channel, text, sms):
    if channel == "bank":
        statement = preview("Account: DEMO-EVAL ****2345\nDate|Narration|UTR|Amount|Dr Cr\n" + text)
        return bank_event(CONNECTION, statement.rows[0], statement.masked_account,
                          statement.account_key, "uploaded_statement")
    if channel == "aa_fixture":
        grant = DepositGrant(CONNECTION, worker.id, DAY, DAY, utcnow() + timedelta(hours=1))
        return collect_deposits(MockDepositProvider(), grant, CONNECTION, None if text == "first" else text).events[0]
    if channel == "gmail":
        return Mail(text).event(CONNECTION, "offline", "fixture")
    if channel == "sms":
        if not sms[text][0]:
            return None
        selection = SelectedSms(**sms[text][0], connection_id=CONNECTION)
    elif channel == "message":
        selection = SelectedMessage(kind=channel, connection_id=CONNECTION, source_id=source.id, text=text)
    elif channel == "csv":
        selection = SelectedCsv(kind=channel, connection_id=CONNECTION, source_id=source.id, csv_content=text)
    elif channel in ("receipt", "settlement"):
        doc = extract_document_transactions(db, worker_id=worker.id, document_type=channel, document_text=text)
        if not doc.items:
            return None
        base = dict(kind="document", connection_id=CONNECTION, document_id=sha256(text.encode()).hexdigest())
        if doc.settlement:
            item = doc.items[0].earning
            selection = SelectedDocument(**base, amount=item.gross_amount, source_id=source.id,
                occurred_at=item.earned_at, incentive_amount=item.incentive_amount, tip_amount=item.tip_amount,
                deduction_amount=item.deduction_amount, settlement=SettlementDetails(
                    bonus_amount=str(doc.settlement.bonuses), expected_payout=str(doc.settlement.expected_payout),
                    expected_payout_at=doc.settlement.expected_payout_at))
        else:
            item = doc.items[0].expense
            selection = SelectedDocument(**base, amount=item.amount, category=item.category,
                                         occurred_at=item.spent_at, expense_type=item.expense_type)
    else:
        raise AssertionError(channel)
    return selected_events(db, worker, selection)[0]


class MockModel:
    """Fixed cue responses. Never sees fixture IDs or expected outputs."""
    def __init__(self):
        self.calls = self.characters = 0

    def __call__(self, *, system_prompt, user_prompt):
        self.calls += 1
        cues = json.loads(user_prompt)["cues"]
        result = {}
        for cue, label in (("garage", "work_expense"), ("tyre", "work_expense"),
                           ("vegetables", "personal_expense"), ("payroll", "other_income"),
                           ("sweep", "savings_transfer")):
            if cue in cues:
                result = {"classification": label, "cue": cue}
                break
        self.characters += len(system_prompt + user_prompt + json.dumps(result))
        return result, "mock"


def predict(db, worker, source, row, sms, model):
    try:
        event = parse(db, worker, source, row["source"], row["input"], sms)
    except HTTPException as exc:
        if exc.status_code != 422:
            raise
        return {}, "rejected"
    except ValueError:
        return {}, "rejected"
    if event is None:
        return {}, "rejected"
    item = normalize(event, source.source_name if event.source_id else None)
    fields = item.model_dump(mode="json", include={
        "amount", "direction", "currency", "status", "reference", "classification", "platform", "counterparty",
    })
    fields["date"] = item.occurred_at.astimezone(KOLKATA).date().isoformat()
    if item.components:
        fields.update(item.components.model_dump(mode="json"))
    if event.bank and model:
        hint = suggest(item, event.bank.description, consent=True, provider=model)
        if hint:
            fields["classification"] = hint.classification
            return fields, "suggestion"
    return fields, item.confidence_band


def metrics(pairs):
    true = sum(a == b and a is not None for a, b in pairs)
    given = sum(b is not None for _, b in pairs)
    gold = sum(a is not None for a, _ in pairs)
    return {"matches": true, "predicted": given, "gold": gold,
            "precision": round(true / given, 4) if given else None,
            "recall": round(true / gold, 4) if gold else None,
            "accuracy": round(sum(a == b for a, b in pairs) / len(pairs), 4)}


def evaluate(rows, sms, hybrid):
    engine = build_engine("sqlite://")
    Base.metadata.create_all(engine)
    model = MockModel()
    fields, matrix, bands, sources = defaultdict(list), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    latency, failures = [], []
    with Session(engine) as db:
        worker = Worker(external_auth_id="fictional", is_synthetic=True)
        source = IncomeSource(worker=worker, source_name="Delivery fixture", work_category="delivery")
        db.add(worker)
        db.flush()
        for row in rows:
            channel = row["source"]
            start = perf_counter_ns()
            actual, band = predict(db, worker, source, row, sms, model if hybrid else None)
            latency.append((perf_counter_ns() - start) / 1e6 + (sms[row["input"]][1] if channel == "sms" else 0))
            gold = row["expected"] or {}
            expected, predicted = gold.get("classification", "reject"), actual.get("classification", "reject")
            matrix[expected][predicted] += 1
            bands[band]["n"] += 1
            bands[band]["label_correct"] += int(expected == predicted)
            sources[channel]["n"] += 1
            sources[channel]["label_correct"] += int(expected == predicted)
            sources[channel]["rejection_correct"] += int(bool(gold) == bool(actual))
            wrong = []
            for key, value in gold.items():
                fields[key].append((value, actual.get(key)))
                if value != actual.get(key):
                    wrong.append(key)
                if key in ("amount", "direction"):
                    sources[channel][key + "_correct"] += int(value == actual.get(key))
            if gold:
                sources[channel]["valid"] += 1
            if wrong or bool(gold) != bool(actual):
                failures.append([row["id"], expected, predicted, wrong])
    engine.dispose()
    labels = {}
    for label in sorted(set(matrix) | {key for counts in matrix.values() for key in counts}):
        tp = matrix[label][label]
        predicted = sum(counts[label] for counts in matrix.values())
        gold = sum(matrix[label].values())
        labels[label] = dict(precision=round(tp / predicted, 4) if predicted else None,
                             recall=round(tp / gold, 4) if gold else None,
                             f1=round(2 * tp / (predicted + gold), 4))
    return {
        "n": len(rows), "fields": {key: metrics(pairs) for key, pairs in fields.items()},
        "confusion_actual_to_predicted": matrix, "labels": labels,
        "macro_f1_excluding_reject": round(statistics.mean(v["f1"] for k, v in labels.items() if k != "reject"), 4),
        "accept_reject_accuracy": round(sum(c["rejection_correct"] for c in sources.values()) / len(rows), 4),
        "bands": bands, "sources": sources, "failures": failures,
        "latency_ms": {"median": round(statistics.median(latency), 4), "p95": round(sorted(latency)[int(.95 * len(latency))], 4)},
        "model_calls": model.calls, "estimated_prompt_and_response_tokens": (model.characters + 3) // 4,
    }


if __name__ == "__main__":
    data = json.loads(DATA.read_text(encoding="utf8"))
    rows = data["rows"]
    sms = local_sms(rows)
    evaluate(rows, sms, False)  # warm the parser and ORM caches
    report = {"dataset_sha256": sha256(DATA.read_bytes()).hexdigest(),
              "deterministic": evaluate(rows, sms, False), "hybrid_mock": evaluate(rows, sms, True)}
    output = ROOT / "docs" / "fixtures" / "extraction-v1-results.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(output)
