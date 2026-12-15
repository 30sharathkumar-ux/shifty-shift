"""Reduce user-selected input in memory. Never put original text or notes on the queue."""

from decimal import Decimal
from hashlib import sha256
import re

from fastapi import HTTPException

from app.models.tables import IncomeSource
from app.schemas.jobs import QueueEvent, SelectedCsv, SelectedDocument, SelectedMessage, SelectedSms
from app.schemas.ledger import EarningBreakdown
from app.services.csv_import import CsvImportError, preview_csv_import
from app.services.document_extractor import extract_document_transactions
from app.services.inbox import owned

MAX_BATCH = 100
# Full match prevents unrelated messages with an incidental number from entering storage.
ALERT = re.compile(
    r"(?P<kind>fuel|petrol|grocery|repair|payout received|earnings)"
    r"(?: (?:total|paid|credited|gross))?[: ]+"
    r"(?:INR|Rs\.?|₹) *(?P<amount>[0-9]{1,12}(?:\.[0-9]{1,2})?)"
    r" (?:on |date: ?)?(?P<date>\d{4}-\d{2}-\d{2})"
    r"(?: ref[: ]+(?P<ref>[A-Za-z0-9_-]{1,48}))?",
    re.IGNORECASE | re.ASCII,
)


def earning_event(connection_id, source_id, external_id, reference, row, parser):
    gross = row.amount if parser == "document" else row.gross_amount
    settlement = getattr(row, "settlement", None)
    payout = getattr(row, "payout_at", None)
    if settlement:
        net = gross + row.incentive_amount + row.tip_amount - row.deduction_amount
        if (Decimal(settlement.bonus_amount) > row.incentive_amount or net < 0
                or (settlement.expected_payout is not None and Decimal(settlement.expected_payout) != net)):
            raise HTTPException(422)
        payout = settlement.expected_payout_at
        if payout and payout < row.occurred_at:
            raise HTTPException(422)
    return QueueEvent(
        connection_id=connection_id, source_id=source_id, external_id=external_id,
        reference=reference, parser=parser, direction="credit", currency="INR",
        economic_type="earning", occurred_at=row.occurred_at if parser == "document" else row.earned_at,
        amount=f"{gross + row.incentive_amount + row.tip_amount:.2f}",
        confidence=getattr(row, "confidence", None), facts=getattr(row, "facts", None),
        csv_bonus=getattr(row, "bonus_amount", None),
        breakdown=EarningBreakdown(
            gross_amount=f"{gross:.2f}", incentive_amount=f"{row.incentive_amount:.2f}",
            tip_amount=f"{row.tip_amount:.2f}", deduction_amount=f"{row.deduction_amount:.2f}",
            payout_at=payout, settlement=settlement,
        ),
    )


def selected_events(db, worker, payload):
    connection = payload.connection_id
    if isinstance(payload, SelectedSms):
        expense_types = {
            "Fuel": "work_related",
            "Vehicle maintenance": "work_related",
            "Food / Groceries": "household",
            "Other Expense": "other",
        }
        if (payload.economic_type == "expense") != (payload.category is not None):
            raise HTTPException(422)
        return [QueueEvent(
            parser="sms", connection_id=connection, external_id="sms:" + payload.fingerprint,
            currency="INR", amount=payload.amount, direction=payload.direction,
            economic_type=payload.economic_type, occurred_at=payload.date + "T00:00:00+05:30",
            source_id=payload.source_id, category=payload.category,
            expense_type=expense_types.get(payload.category),
        )]

    if isinstance(payload, SelectedCsv):
        if len(payload.csv_content.encode()) > 256 * 1024:
            raise HTTPException(413)
        source = owned(db, worker, IncomeSource, payload.source_id)
        try:
            preview = preview_csv_import(
                db, worker_id=worker.id, source=source, csv_content=payload.csv_content,
            )
        except CsvImportError:
            raise HTTPException(422) from None
        if preview.total_rows > MAX_BATCH:
            raise HTTPException(413)
        events = []
        for row in preview.rows:
            if row.status not in {"ready", "review"}:
                continue
            # The server's own SHA-256 prefix may contain a long run of digits.
            # Compare with the recomputed digest, never trust a csv_ prefix alone.
            supplied_reference = row.reference_id != row.fingerprint
            if (row.currency != "INR" or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,120}", row.reference_id)
                    or (supplied_reference and re.search(
                        r"otp|password|passcode|pin[-_:]?\d|\d{10,}", row.reference_id, re.I
                    ))):
                raise HTTPException(422)
            key = sha256(f"{source.id}:{row.reference_id}".encode()).hexdigest()
            events.append(earning_event(connection, source.id, "csv:" + key, row.reference_id, row, "csv"))
        if not events:
            raise HTTPException(422)
        return events

    if isinstance(payload, SelectedMessage):
        if len(payload.text.encode()) > 2048:
            raise HTTPException(413)
        match = ALERT.fullmatch(payload.text.strip())
        if not match:
            raise HTTPException(422)
        kind = match["kind"].lower()
        ref = match["ref"]
        if ref and re.search(r"otp|password|passcode|pin|\d{10,}", ref, re.I):
            raise HTTPException(422)
        identity = ref or f"{kind}:{match['amount']}:{match['date']}"
        key = "msg:" + sha256(identity.encode()).hexdigest()
        if kind == "payout received":
            return [QueueEvent(
                parser="message", connection_id=connection, external_id=key, currency="INR",
                amount=f"{Decimal(match['amount']):.2f}", direction="credit",
                economic_type="payout_receipt", occurred_at=match["date"] + "T00:00:00+05:30",
            )]
        # Only send the validated date, category and amount to the local parser.
        result = extract_document_transactions(
            db, worker_id=worker.id, document_type="receipt",
            document_text=f"{kind} INR {match['amount']} {match['date']}",
        )
        if result.proposed_earnings and payload.source_id:
            return [earning_event(connection, payload.source_id, key, key,
                                  result.proposed_earnings[0], "message")]
        if not result.proposed_expenses:
            raise HTTPException(422)
        expense = result.proposed_expenses[0]
        return [QueueEvent(
            parser="message", connection_id=connection, external_id=key, currency="INR",
            amount=f"{expense.amount:.2f}", direction="debit", economic_type="expense",
            category=expense.category, expense_type=expense.expense_type, occurred_at=expense.spent_at,
        )]

    if isinstance(payload, SelectedDocument):
        key = "doc:" + payload.document_id
        if payload.source_id and not payload.category and not payload.expense_type:
            return [earning_event(connection, payload.source_id, key, key, payload, "document")]
        if payload.source_id or payload.settlement or any((payload.incentive_amount, payload.tip_amount, payload.deduction_amount)):
            raise HTTPException(422)
        return [QueueEvent(
            parser="document", connection_id=connection, external_id=key, currency="INR",
            amount=f"{payload.amount:.2f}", direction="debit", economic_type="expense",
            category=payload.category, expense_type=payload.expense_type, occurred_at=payload.occurred_at,
            confidence=payload.confidence, facts=payload.facts,
        )]
    raise HTTPException(422)
