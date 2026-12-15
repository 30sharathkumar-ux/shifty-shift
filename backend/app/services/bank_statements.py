"""Normalize the documented Indian bank fixtures without heuristically merging rows."""

import csv
from datetime import date, datetime, time
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import re

from app.models.ledger_backfill_v1 import KOLKATA
from app.schemas.bank import BankEvidence, BankRow, StatementPreview, StatementRow
from app.schemas.jobs import QueueEvent
from app.services.financial_extraction import POSTING, bank_label
from app.services.csv_import import _parse_money
from app.services.document_extractor import PRIVATE_DOCUMENT_TEXT

MAX_ROWS = 100
MAX_TEXT_BYTES = 64 * 1024
ACCOUNT = re.compile(r"^(DEMO-[A-Z0-9-]{1,32}) (\*{4}[0-9]{4})$")
AMOUNT = re.compile(r"-?(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?$")
HEADERS = {
    "status": "status", "transaction status": "status", "payment status": "status",
    "date": "date", "transaction date": "date", "txn date": "date", "posting date": "date",
    "value date": "value_date", "value dt": "value_date",
    "description": "description", "narration": "description", "particulars": "description",
    "reference": "reference", "ref no": "reference", "utr": "reference", "transaction id": "reference",
    "debit": "debit", "withdrawal": "debit", "withdrawal amount": "debit",
    "credit": "credit", "deposit": "credit", "deposit amount": "credit",
    "amount": "amount", "direction": "direction", "dr cr": "direction",
    "currency": "currency", "ccy": "currency",
    "balance": "balance", "running balance": "balance", "available balance": "available_balance",
}


class StatementError(ValueError):
    """Contains only controlled messages or a row number."""


def statement_date(value: str) -> date:
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            pass
    raise ValueError("Invalid transaction or value date")


def money(value: str, *, signed=False) -> Decimal | None:
    value = re.sub(r"^(?:INR\s+|Rs\.?\s+|\u20b9\s*)", "", value.strip(), flags=re.I)
    if not value:
        return None
    if not AMOUNT.fullmatch(value) or (not signed and value.startswith("-")):
        raise ValueError("Invalid amount or precision")
    result = _parse_money(value.removeprefix("-"))
    return -result if value.startswith("-") and result else result


def safe_description(value: str) -> str:
    if PRIVATE_DOCUMENT_TEXT.search(value):
        raise ValueError("Private codes are excluded")
    redacted = re.sub(r"https?://\S+|[^\s@]+@[^\s@]+|\d{6,}|\b(?:\d[ -]?){7}\d\b",
                      "[redacted]", value, flags=re.I)
    normalized = " ".join(redacted.split())
    if len(normalized) > 120:
        raise ValueError("Description too long to classify safely")
    return normalized


def classify(row: BankRow) -> StatementRow:
    description = safe_description(row.description)
    label, _, _ = bank_label(description, row.direction)
    kind, _, expense_type, _ = POSTING.get(label, ("unknown", None, None, None))
    return StatementRow(**(row.model_dump() | {"description": description}),
                        classification=label, economic_type=kind, expense_type=expense_type)


def read_rows(text: str):
    if len(text.encode("utf-8")) > MAX_TEXT_BYTES or "\x00" in text or PRIVATE_DOCUMENT_TEXT.search(text):
        raise StatementError("Use a bounded fictional statement without private codes.")
    lines = [line.strip() for line in text.lstrip("\ufeff").splitlines() if line.strip()]
    if not lines or not lines[0].startswith("Account: "):
        raise StatementError("Add an Account line with a DEMO identifier and a four-digit mask.")
    account = ACCOUNT.fullmatch(lines[0].removeprefix("Account: ").strip())
    if not account:
        raise StatementError("Account must be fictional and already masked.")
    metadata = {}
    table = []
    for line in lines[1:]:
        label, separator, value = line.partition(":")
        if separator and label.lower() in {"opening balance", "closing balance"}:
            key = label.lower()
            if key in metadata:
                raise StatementError("Opening and closing balances must appear at most once.")
            try:
                metadata[key] = money(value, signed=True)
            except ValueError:
                raise StatementError("Invalid opening or closing balance.") from None
        else:
            table.append(line)
    if len(table) < 2:
        raise StatementError("Include a transaction header and at least one transaction.")
    delimiter = "|" if "|" in table[0] else ","
    parsed = csv.reader(StringIO("\n".join(table)), delimiter=delimiter, strict=True, skipinitialspace=True)
    columns = [HEADERS.get(re.sub(r"[_. /-]+", " ", value.strip().lower())) for value in next(parsed)]
    known = [column for column in columns if column]
    split = {"debit", "credit"}
    single = {"amount", "direction"}
    if (len(known) != len(set(known)) or not {"date", "description", "reference"} <= set(known)
            or not ((split <= set(known) and not single.intersection(known))
                    or (single <= set(known) and not split.intersection(known)))):
        raise StatementError("Check the supported column names, including transaction references and debit/credit.")
    rows = []
    for index, values in enumerate(parsed, 1):
        if index > MAX_ROWS:
            raise StatementError("Split the statement into batches of up to 100 rows.")
        if len(values) != len(columns):
            raise StatementError(f"Row {index} has the wrong number of columns.")
        row = {key: value.strip() for key, value in zip(columns, values) if key}
        try:
            if row.get("currency", "INR").upper() != "INR":
                raise ValueError("Expected INR")
            if "amount" in row:
                amount = money(row["amount"])
                direction = {"CR": "credit", "DR": "debit", "CREDIT": "credit", "DEBIT": "debit"}[row["direction"].upper()]
            else:
                debit, credit = money(row["debit"]), money(row["credit"])
                if bool(debit) == bool(credit):
                    raise ValueError("Expected exactly one debit or credit")
                amount, direction = (credit, "credit") if credit else (debit, "debit")
            if not amount:
                raise ValueError("Expected a positive transaction amount")
            description = row["description"]
            if "status" in row:
                state = row["status"].lower()
                if state in {"failed", "declined", "pending", "scheduled", "processing", "cancelled"}:
                    description = state + " " + description
                elif state not in {"success", "successful", "posted", "settled", "completed", "paid"}:
                    raise ValueError("Unknown status")
            rows.append(classify(BankRow(
                transaction_date=statement_date(row["date"]),
                value_date=statement_date(row["value_date"]) if row.get("value_date") else None,
                description=safe_description(description),
                reference=row["reference"].upper(), amount=f"{amount:.2f}", direction=direction,
                balance=as_money(money(row.get("balance", ""), signed=True)),
                available_balance=as_money(money(row.get("available_balance", ""), signed=True)),
            )))
        except (ValueError, KeyError):
            raise StatementError(f"Row {index} has an invalid date, INR amount, reference, direction or description.") from None
    return account, metadata, rows


def as_money(value: Decimal | None) -> str | None:
    return f"{value:.2f}" if value is not None else None


def preview(text: str) -> StatementPreview:
    try:
        account, metadata, rows = read_rows(text)
    except csv.Error:
        raise StatementError("Malformed CSV quoting.") from None
    keys = [(row.reference, row.direction) for row in rows]
    if len(set(keys)) != len(keys):
        raise StatementError("A transaction reference repeats in the same direction. Verify the affected rows.")
    opening, closing = metadata.get("opening balance"), metadata.get("closing balance")
    credits = sum((Decimal(row.amount) for row in rows if row.direction == "credit"), Decimal("0.00"))
    debits = sum((Decimal(row.amount) for row in rows if row.direction == "debit"), Decimal("0.00"))
    issues = []
    if any(a.transaction_date > b.transaction_date for a, b in zip(rows, rows[1:])):
        issues.append("Arrange transactions in ascending posting order.")
    if opening is not None and closing is not None and opening + credits - debits != closing:
        issues.append("Opening balance plus credits minus debits differs from the closing balance.")
    running = opening
    for index, row in enumerate(rows, 1):
        if running is not None:
            running += Decimal(row.amount) if row.direction == "credit" else -Decimal(row.amount)
        if row.balance is not None:
            stated = Decimal(row.balance)
            if running is not None and stated != running:
                issues.append(f"Running balance differs at row {index}.")
            running = stated
    if closing is not None and running is not None and closing != running and not issues:
        issues.append("Final running balance differs from the closing balance.")
    return StatementPreview(
        masked_account=account[2], account_key=sha256(f"{account[1]}:{account[2]}".encode()).hexdigest(),
        rows=rows, opening_balance=as_money(opening), closing_balance=as_money(closing),
        total_credits=as_money(credits), total_debits=as_money(debits), issues=issues,
        balance_status="inconsistent" if issues else "verified" if opening is not None and closing is not None else "partial",
        fingerprint=sha256(text.encode()).hexdigest(),
    )


def bank_event(connection_id, row: StatementRow, mask: str, account_key: str, origin: str) -> QueueEvent:
    digest = sha256(f"{origin}:{account_key}:{row.reference}:{row.direction}".encode()).hexdigest()
    label, _, _ = bank_label(row.description, row.direction)
    return QueueEvent(
        connection_id=connection_id, external_id="bank:" + digest,
        parser="bank_statement" if origin == "uploaded_statement" else "aa_fixture",
        currency="INR", amount=row.amount, direction=row.direction, reference=row.reference,
        occurred_at=datetime.combine(row.transaction_date, time.min, KOLKATA),
        masked_account=mask, economic_type=row.economic_type, expense_type=row.expense_type,
        category=POSTING[label][3] if label in POSTING else None,
        bank=BankEvidence(origin=origin, account_key=account_key, description=row.description,
                          value_date=row.value_date, balance=row.balance, available_balance=row.available_balance),
    )
