"""CSV payout import parser, preview builder, and deduplicated commit service."""

import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ledger import LedgerOperation
from app.models.ledger_backfill_v1 import utc
from app.models.tables import Earning, IncomeSource, Worker
from app.schemas.csv_import import (
    CsvImportCommitResponse,
    CsvImportPreviewResponse,
    CsvPreviewRow,
)
from app.services.audit import record_audit_event
from app.services.ledger import post_records
from app.services.financial_engine import quantize_money


MAX_CSV_ROWS = 2000


class CsvImportError(ValueError):
    """Raised when CSV structure or confirmation fails validation."""


_HEADER_ALIASES = {
    "gross": "gross_amount",
    "gross_amount": "gross_amount",
    "amount": "gross_amount",
    "payout": "gross_amount",
    "incentive": "incentive_amount",
    "incentives": "incentive_amount",
    "incentive_amount": "incentive_amount",
    "bonus": "bonus_amount",
    "bonuses": "bonus_amount",
    "tip": "tip_amount",
    "tips": "tip_amount",
    "tip_amount": "tip_amount",
    "deduction": "deduction_amount",
    "deductions": "deduction_amount",
    "deduction_amount": "deduction_amount",
    "fees": "deduction_amount",
    "fee": "deduction_amount",
    "currency": "currency",
    "earned_at": "earned_at",
    "date": "earned_at",
    "earning_date": "earned_at",
    "payout_at": "payout_at",
    "payout_date": "payout_at",
    "reference_id": "reference_id",
    "transaction_id": "reference_id",
    "txn_id": "reference_id",
    "ref_id": "reference_id",
    "status": "status",
    "payment_status": "status",
    "transaction_status": "status",
    "notes": "notes",
    "note": "notes",
}


def _parse_money(raw: str | None, default: Decimal | None = None) -> Decimal:
    cleaned = (raw or "").strip()
    if cleaned and not re.fullmatch(
        r"(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?",
        cleaned,
    ):
        raise ValueError("Invalid money amount or precision")
    cleaned = cleaned.replace(",", "")
    if not cleaned:
        if default is not None:
            return default
        raise ValueError("Missing required money value")
    try:
        val = quantize_money(Decimal(cleaned))
    except InvalidOperation as exc:
        raise ValueError("Invalid money amount") from exc
    if not val.is_finite() or val < 0 or val >= Decimal("1000000000000"):
        raise ValueError("Money amount out of range")
    return val


def _parse_datetime(raw: str | None, *, required: bool) -> datetime | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        if required:
            raise ValueError("Missing earned_at date")
        return None

    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue

    raise ValueError("Unrecognized date format (use YYYY-MM-DD or ISO-8601)")


def _build_fingerprint(
    *,
    source_id: uuid.UUID,
    earned_at: datetime,
    gross: Decimal,
    incentive: Decimal,
    tip: Decimal,
    deduction: Decimal,
    currency: str,
) -> str:
    canonical = (
        f"{source_id}|{utc(earned_at).isoformat()}|"
        f"{gross:.2f}|{incentive:.2f}|{tip:.2f}|{deduction:.2f}|{currency}"
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
    return f"csv_{digest}"


def _normalize_row(raw_row: dict[str | None, str | None]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key, val in raw_row.items():
        if key is None:
            continue
        canonical_key = _HEADER_ALIASES.get(key.strip().lower())
        if canonical_key and canonical_key not in normalized:
            normalized[canonical_key] = (val or "").strip()
    return normalized


def preview_csv_import(
    db: Session,
    *,
    worker_id: uuid.UUID,
    source: IncomeSource,
    csv_content: str,
    default_currency: str = "INR",
) -> CsvImportPreviewResponse:
    """Parse CSV text, validate rows, and detect duplicates without modifying the DB."""
    stripped = csv_content.lstrip("\ufeff").strip()
    if not stripped:
        raise CsvImportError("CSV content is empty")

    reader = csv.DictReader(io.StringIO(stripped))
    if not reader.fieldnames:
        raise CsvImportError("CSV header row is missing")

    keys = [_HEADER_ALIASES[h.strip().lower()] for h in reader.fieldnames if h.strip().lower() in _HEADER_ALIASES]
    if len(keys) != len(set(keys)):
        raise CsvImportError("Ambiguous duplicate financial columns")
    mapped_headers = {_HEADER_ALIASES.get(h.strip().lower()) for h in reader.fieldnames if h}
    if "gross_amount" not in mapped_headers or "earned_at" not in mapped_headers:
        raise CsvImportError(
            "CSV must include gross_amount (or gross/amount) and earned_at (or date) columns"
        )

    # Match both historical generated keys and supplied references. Equal
    # components under distinct supplied references can be distinct jobs.
    fingerprints = {}
    refs = {}
    for entry in db.scalars(select(Earning).where(
        Earning.worker_id == worker_id, Earning.source_id == source.id,
    )):
        existing = _build_fingerprint(
            source_id=source.id, earned_at=entry.earned_at, gross=entry.gross_amount,
            incentive=entry.incentive_amount, tip=entry.tip_amount,
            deduction=entry.deduction_amount, currency=entry.currency,
        )
        if entry.reference_id:
            refs[entry.reference_id.upper()] = existing
        fingerprints.setdefault(existing, set()).add(entry.reference_id)
    seen_in_batch = set()
    review_count = 0
    preview_rows: list[CsvPreviewRow] = []
    ready_count = 0
    duplicate_count = 0
    invalid_count = 0
    total_ready_gross = Decimal("0.00")
    total_ready_deductions = Decimal("0.00")
    normalized_default_currency = default_currency.strip().upper()

    for idx, raw_row in enumerate(reader, start=1):
        if idx > MAX_CSV_ROWS:
            raise CsvImportError(f"CSV exceeds maximum allowed {MAX_CSV_ROWS} rows per import")

        row = _normalize_row(raw_row)
        try:
            if "status" in row and row["status"].lower() not in {"earned", "completed", "paid", "settled", "success"}:
                raise ValueError("Verify payment status before importing")
            if None in raw_row:
                raise ValueError("Unexpected extra columns")
            gross = _parse_money(row.get("gross_amount"))
            incentive = _parse_money(row.get("incentive_amount"), default=Decimal("0.00"))
            bonus = _parse_money(row["bonus_amount"]) if row.get("bonus_amount") else None
            incentive += bonus or Decimal("0.00")
            if incentive >= Decimal("1000000000000"):
                raise ValueError("Combined incentives exceed the supported limit")
            tip = _parse_money(row.get("tip_amount"), default=Decimal("0.00"))
            deduction = _parse_money(row.get("deduction_amount"), default=Decimal("0.00"))
            if gross + incentive + tip <= Decimal("0.00"):
                raise ValueError("Total of gross, incentive, and tip must be > 0")

            currency = (row.get("currency") or normalized_default_currency).strip().upper()
            if len(currency) != 3 or not currency.isalpha():
                raise ValueError("Invalid currency")

            earned_at = _parse_datetime(row.get("earned_at"), required=True)
            payout_at = _parse_datetime(row.get("payout_at"), required=False)
            assert earned_at is not None
            if payout_at and payout_at < earned_at:
                raise ValueError("Payout precedes earning")

            fingerprint = _build_fingerprint(
                source_id=source.id,
                earned_at=earned_at,
                gross=gross,
                incentive=incentive,
                tip=tip,
                deduction=deduction,
                currency=currency,
            )
            effective_ref = row.get("reference_id") or fingerprint

            identity = effective_ref.upper()
            if identity in refs and refs[identity] != fingerprint:
                raise ValueError("Reference reused with conflicting financial fields")
            if identity in refs:
                duplicate_count += 1
                reason = (
                    "Duplicate entry within the same CSV file"
                    if identity in seen_in_batch
                    else "Already imported or recorded with matching reference/fingerprint"
                )
                preview_rows.append(
                    CsvPreviewRow(
                        row_number=idx,
                        status="duplicate",
                        bonus_amount=bonus,
                        reason=reason,
                        reference_id=effective_ref,
                        fingerprint=fingerprint,
                        gross_amount=gross,
                        incentive_amount=incentive,
                        tip_amount=tip,
                        deduction_amount=deduction,
                        currency=currency,
                        earned_at=earned_at,
                        payout_at=payout_at,
                        notes=row.get("notes") or None,
                    )
                )
                continue

            prior = fingerprints.get(fingerprint, set())
            review = bool(prior and (not row.get("reference_id") or fingerprint in prior or None in prior
                                     or any((ref or "").startswith(("doc:", "msg:")) for ref in prior)))
            refs[identity] = fingerprint
            fingerprints.setdefault(fingerprint, set()).add(effective_ref)
            seen_in_batch.add(identity)
            if review:
                review_count += 1
            else:
                ready_count += 1
                total_ready_gross += gross + incentive + tip
                total_ready_deductions += deduction

            preview_rows.append(
                CsvPreviewRow(
                    row_number=idx,
                    status="review" if review else "ready",
                    reason="Matching earning details. Compare in Inbox." if review else None,
                    bonus_amount=bonus,
                    reference_id=effective_ref,
                    fingerprint=fingerprint,
                    gross_amount=gross,
                    incentive_amount=incentive,
                    tip_amount=tip,
                    deduction_amount=deduction,
                    currency=currency,
                    earned_at=earned_at,
                    payout_at=payout_at,
                    notes=row.get("notes") or None,
                )
            )
        except ValueError as exc:
            invalid_count += 1
            preview_rows.append(
                CsvPreviewRow(
                    row_number=idx,
                    status="invalid",
                    reason=str(exc),
                    currency=normalized_default_currency,
                )
            )

    return CsvImportPreviewResponse(
        source_id=source.id,
        source_name=source.source_name,
        total_rows=len(preview_rows),
        review_count=review_count,
        ready_count=ready_count,
        duplicate_count=duplicate_count,
        invalid_count=invalid_count,
        total_ready_gross_income=quantize_money(total_ready_gross),
        total_ready_deductions=quantize_money(total_ready_deductions),
        currency=normalized_default_currency,
        rows=preview_rows,
    )


def commit_csv_import(
    db: Session,
    *,
    worker_id: uuid.UUID,
    source: IncomeSource,
    csv_content: str,
    default_currency: str = "INR",
    confirmed: bool = True,
    operation: LedgerOperation | None = None,
) -> CsvImportCommitResponse:
    """Persist confirmed non-duplicate CSV rows and write an audit trail event."""
    if not confirmed:
        raise CsvImportError("User confirmation is required before committing CSV import")

    from app.services.reconciliation import serialize

    serialize(db, worker_id)
    preview = preview_csv_import(
        db,
        worker_id=worker_id,
        source=source,
        csv_content=csv_content,
        default_currency=default_currency,
    )

    if preview.review_count:
        raise CsvImportError("Resolve possible duplicates in the inbox")
    created_earnings: list[Earning] = []
    for row in preview.rows:
        if row.status != "ready":
            continue
        assert row.gross_amount is not None
        assert row.earned_at is not None

        earning = Earning(
            worker_id=worker_id,
            source_id=source.id,
            gross_amount=row.gross_amount,
            incentive_amount=row.incentive_amount,
            tip_amount=row.tip_amount,
            deduction_amount=row.deduction_amount,
            currency=row.currency,
            earned_at=row.earned_at,
            payout_at=row.payout_at,
            reference_id=row.reference_id,
            verification_status="imported",
            data_provenance="imported",
            notes=row.notes or "CSV import",
        )
        created_earnings.append(earning)

    post_records(db, db.get(Worker, worker_id), created_earnings, recorded_via="csv_import")

    record_audit_event(
        db,
        worker_id=worker_id,
        actor_type="worker",
        event_type="csv_import_committed",
        resource_type="income_source",
        resource_id=str(source.id),
        event_metadata={
            "imported_count": len(created_earnings),
            "skipped_duplicate_count": preview.duplicate_count,
            "skipped_invalid_count": preview.invalid_count,
        },
    )
    result = CsvImportCommitResponse(
        source_id=source.id,
        imported_count=len(created_earnings),
        skipped_duplicate_count=preview.duplicate_count,
        skipped_invalid_count=preview.invalid_count,
        imported_earning_ids=[e.id for e in created_earnings],
    )
    if operation:
        operation.result = result.model_dump(mode="json")
    db.commit()
    return result
