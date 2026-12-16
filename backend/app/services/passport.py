"""Phase 17 Worker-Controlled Income Passport service.

Reconciles strictly to confirmed/posted ledger totals without creating a universal
identity, hidden credit score, or leaking raw SMS/email/credential payloads.
"""

from collections import defaultdict
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import hashlib
import io
import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.summary import activity_posting, activity_rows
from app.models.ledger import CanonicalTransaction as Tx, IncomePassport
from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.models.tables import IncomeSource, Worker, utcnow
from app.schemas.passport import (
    PassportExportOut,
    PassportExportRequest,
    PassportPreviewOut,
    PassportRecordSummary,
    PassportSourceCoverage,
    SharedPassportOut,
)
from app.services.audit import record_audit_event
from app.services.financial_engine import calculate_recorded_activity, quantize_money


def _hash_share_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _redacted_worker_label(worker: Worker) -> str:
    raw = (worker.name or "Worker").replace("(Demo)", "").strip()
    first = raw.split()[0] if raw else "Worker"
    return f"{first} (Synthetic Demo)" if worker.is_synthetic else first


def _verification_level_for_counts(counts: dict[str, int]) -> str:
    if counts.get("partner_verified", 0) > 0:
        return "partner_verified"
    if counts.get("imported", 0) > 0:
        return "imported_statement"
    return "self_reported"


def build_passport_preview(
    db: Session,
    *,
    worker: Worker,
    start_date: date,
    end_date: date,
    currency: str = "INR",
) -> PassportPreviewOut:
    """Build a strictly redacted, ledger-reconciled Income Passport preview."""
    expected_currency = currency.strip().upper()
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="period_start must not exceed period_end")
    if (end_date - start_date).days > 365:
        raise HTTPException(status_code=422, detail="Passport period cannot exceed 366 calendar days")

    with activity_rows(db, worker, start_date, end_date, expected_currency) as rows_iter:
        rows = list(rows_iter)

    activity = calculate_recorded_activity(
        (activity_posting(row) for row in rows),
        start_date=start_date,
        end_date=end_date,
        currency=expected_currency,
    )

    source_map = {
        s.id: s
        for s in db.scalars(select(IncomeSource).where(IncomeSource.worker_id == worker.id)).all()
    }

    by_source_gross: dict[uuid.UUID | None, Decimal] = defaultdict(lambda: Decimal("0.00"))
    by_source_net: dict[uuid.UUID | None, Decimal] = defaultdict(lambda: Decimal("0.00"))
    by_source_count: dict[uuid.UUID | None, int] = defaultdict(int)
    by_source_prov: dict[uuid.UUID | None, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    overall_prov: dict[str, int] = defaultdict(int)
    active_days: set[date] = set()

    for row in rows:
        prov = row.provenance or "manual"
        overall_prov[prov] += 1
        day = (
            utc(row.received_at).astimezone(KOLKATA).date()
            if row.economic_type == "payout_receipt" and row.received_at
            else row.effective_date
        )
        active_days.add(day)
        if row.economic_type == "earning":
            gross = quantize_money(row.amount + row.incentive_amount + row.tip_amount)
            net_d = quantize_money(max(Decimal("0.00"), gross - row.deduction_amount))
            by_source_gross[row.source_id] += gross
            by_source_net[row.source_id] += net_d
            by_source_count[row.source_id] += 1
            by_source_prov[row.source_id][prov] += 1

    coverage_list: list[PassportSourceCoverage] = []
    for src_id, count in by_source_count.items():
        src = source_map.get(src_id) if src_id else None
        prov_counts = dict(by_source_prov[src_id])
        coverage_list.append(
            PassportSourceCoverage(
                source_name=src.source_name if src else "Unattributed Source",
                work_category=src.work_category if src else "other",
                earned_gross=quantize_money(by_source_gross[src_id]),
                earned_net_of_deductions=quantize_money(by_source_net[src_id]),
                record_count=count,
                provenance_counts=prov_counts,
                verification_level=_verification_level_for_counts(prov_counts),
            )
        )
    coverage_list.sort(key=lambda item: item.earned_gross, reverse=True)

    if worker.is_synthetic:
        verification_status = "synthetic_demo"
    elif not rows:
        verification_status = "no_records"
    elif overall_prov.get("partner_verified", 0) > 0 and overall_prov.get("manual", 0) == 0:
        verification_status = "partner_verified"
    elif overall_prov.get("imported", 0) > 0 or overall_prov.get("partner_verified", 0) > 0:
        verification_status = "partially_verified"
    else:
        verification_status = "self_reported_only"

    earned_net = quantize_money(activity.earned_income.amount or Decimal("0.00"))
    platform_deductions = quantize_money(activity.recorded_platform_deductions or Decimal("0.00"))
    earned_gross = quantize_money(earned_net + platform_deductions)
    received_cash = quantize_money(activity.received_cash.amount or Decimal("0.00"))
    recorded_work_costs = quantize_money(activity.work_costs.amount or Decimal("0.00"))
    net_work_earnings = quantize_money(activity.net_work_earnings.amount or Decimal("0.00"))
    personal_expenses = quantize_money(activity.personal_spending.amount or Decimal("0.00"))
    remaining_recorded_cash = quantize_money(activity.remaining_recorded_cash.amount or Decimal("0.00"))

    disclosures: list[str] = []
    if worker.is_synthetic:
        disclosures.append("Synthetic demo profile — illustrative sample data only, not valid for live underwriting.")
    if not rows:
        disclosures.append("No confirmed ledger postings recorded in this period.")
    if activity.work_costs.amount is None:
        disclosures.append("No work-related expenses recorded in this period; net work earnings could be overstated.")
    if overall_prov.get("manual", 0) > 0:
        disclosures.append(
            f"{overall_prov['manual']} self-reported manual entry/entries included; not independently bank-verified."
        )
    if received_cash < earned_net:
        disclosures.append("Recorded cash receipts are lower than earned income (pending or unlinked settlements may exist).")

    return PassportPreviewOut(
        worker_label=_redacted_worker_label(worker),
        is_synthetic=worker.is_synthetic,
        period_start=start_date,
        period_end=end_date,
        currency=expected_currency,
        earned_gross=earned_gross,
        platform_deductions=platform_deductions,
        earned_net=earned_net,
        received_cash=received_cash,
        recorded_work_costs=recorded_work_costs,
        net_work_earnings=net_work_earnings,
        personal_expenses=personal_expenses,
        remaining_recorded_cash=remaining_recorded_cash,
        overall_verification_status=verification_status,
        coverage_days_with_records=len(active_days),
        total_period_days=(end_date - start_date).days + 1,
        provenance_summary=dict(overall_prov),
        source_coverage=coverage_list,
        missing_data_disclosures=disclosures,
        privacy_notice=(
            "Redacted summary only: excludes raw SMS, email bodies, bank account numbers, and internal identifiers. "
            "ShiftShield does not generate hidden credit scores or universal worker IDs."
        ),
        disclaimer=(
            "Worker-controlled summary reconciled to confirmed ledger postings. "
            "Authorized partner underwriting remains the partner's responsibility."
        ),
    )


def format_passport_exports(
    preview: PassportPreviewOut,
    *,
    purpose: str,
    recipient_label: str | None,
    expires_at: datetime,
) -> tuple[str, str]:
    lines = [
        f"ShiftShield Worker-Controlled Income Passport — {preview.worker_label}",
        f"Period: {preview.period_start.isoformat()} to {preview.period_end.isoformat()} ({preview.total_period_days} days)",
        f"Purpose: {purpose}" + (f" | Recipient: {recipient_label}" if recipient_label else ""),
        f"Verification Status: {preview.overall_verification_status} | Synthetic: {'YES' if preview.is_synthetic else 'NO'}",
        f"Expires: {expires_at.strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        f"Earned Gross:         {preview.earned_gross} {preview.currency}",
        f"Platform Deductions: -{preview.platform_deductions} {preview.currency}",
        f"Earned Net:           {preview.earned_net} {preview.currency}",
        f"Received Cash:        {preview.received_cash} {preview.currency}",
        f"Work Costs:          -{preview.recorded_work_costs} {preview.currency}",
        f"Net Work Earnings:    {preview.net_work_earnings} {preview.currency}",
        "",
        "Source Coverage:",
    ]
    for src in preview.source_coverage:
        lines.append(
            f"- {src.source_name} ({src.work_category}): {src.earned_net_of_deductions} {preview.currency} "
            f"[{src.record_count} shifts; {src.verification_level}]"
        )
    if preview.missing_data_disclosures:
        lines.append("")
        lines.append("Disclosures:")
        for d in preview.missing_data_disclosures:
            lines.append(f"- {d}")
    lines.append("")
    lines.append(preview.privacy_notice)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Field", "Value", "Currency", "Verification_or_Note"])
    writer.writerow(["Passport", "Worker", preview.worker_label, preview.currency, preview.overall_verification_status])
    writer.writerow(["Passport", "Synthetic", str(preview.is_synthetic), preview.currency, purpose])
    writer.writerow(["Totals", "Earned Gross", str(preview.earned_gross), preview.currency, "posted"])
    writer.writerow(["Totals", "Platform Deductions", str(preview.platform_deductions), preview.currency, "deducted"])
    writer.writerow(["Totals", "Earned Net", str(preview.earned_net), preview.currency, "net of deductions"])
    writer.writerow(["Totals", "Received Cash", str(preview.received_cash), preview.currency, "payout_receipt"])
    writer.writerow(["Totals", "Recorded Work Costs", str(preview.recorded_work_costs), preview.currency, "work_related"])
    writer.writerow(["Totals", "Net Work Earnings", str(preview.net_work_earnings), preview.currency, "earned minus work costs"])
    for src in preview.source_coverage:
        writer.writerow(["Source", src.source_name, str(src.earned_net_of_deductions), preview.currency, src.verification_level])

    return "\n".join(lines), buf.getvalue()


def export_passport(
    db: Session,
    *,
    worker: Worker,
    req: PassportExportRequest,
) -> PassportExportOut:
    if not req.worker_reviewed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Worker must explicitly review and confirm passport contents before sharing.",
        )

    end_date = req.period_end or utcnow().astimezone(KOLKATA).date()
    start_date = req.period_start or (end_date - timedelta(days=29))
    preview = build_passport_preview(
        db,
        worker=worker,
        start_date=start_date,
        end_date=end_date,
        currency=req.currency,
    )

    now = utcnow()
    expires_at = now + timedelta(hours=req.expires_in_hours)
    share_token = secrets.token_urlsafe(24)
    passport_id = uuid.uuid4()

    plain_text, csv_text = format_passport_exports(
        preview,
        purpose=req.purpose.strip(),
        recipient_label=req.recipient_label.strip() if req.recipient_label else None,
        expires_at=expires_at,
    )

    row = IncomePassport(
        id=passport_id,
        worker_id=worker.id,
        period_start=start_date,
        period_end=end_date,
        currency=preview.currency,
        purpose=req.purpose.strip(),
        recipient_label=req.recipient_label.strip() if req.recipient_label else None,
        share_token_hash=_hash_share_token(share_token),
        is_synthetic=worker.is_synthetic,
        reviewed_by_worker=True,
        expires_at=expires_at,
        revoked_at=None,
        snapshot_json=preview.model_dump(mode="json"),
        created_at=now,
    )
    db.add(row)
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="income_passport_exported",
        resource_type="income_passport",
        resource_id=str(passport_id),
        event_metadata={"purpose": row.purpose, "is_synthetic": row.is_synthetic},
    )
    db.commit()

    return PassportExportOut(
        passport_id=passport_id,
        share_token=share_token,
        share_url=f"/api/v1/passport/share/{share_token}",
        purpose=row.purpose,
        recipient_label=row.recipient_label,
        expires_at=expires_at,
        revoked_at=None,
        created_at=now,
        preview=preview,
        plain_text_export=plain_text,
        csv_export=csv_text,
    )


def list_passports(db: Session, *, worker: Worker) -> list[PassportRecordSummary]:
    now = utcnow()
    rows = db.scalars(
        select(IncomePassport)
        .where(IncomePassport.worker_id == worker.id)
        .order_by(IncomePassport.created_at.desc())
        .limit(25)
    ).all()
    out: list[PassportRecordSummary] = []
    for r in rows:
        if r.revoked_at is not None:
            st = "revoked"
        elif utc(r.expires_at) <= now:
            st = "expired"
        else:
            st = "active"
        out.append(
            PassportRecordSummary(
                passport_id=r.id,
                period_start=r.period_start,
                period_end=r.period_end,
                currency=r.currency,
                purpose=r.purpose,
                recipient_label=r.recipient_label,
                is_synthetic=r.is_synthetic,
                status=st,
                expires_at=utc(r.expires_at),
                revoked_at=utc(r.revoked_at) if r.revoked_at else None,
                created_at=utc(r.created_at),
            )
        )
    return out


def revoke_passport(db: Session, *, worker: Worker, passport_id: uuid.UUID) -> PassportRecordSummary:
    row = db.scalar(
        select(IncomePassport).where(
            IncomePassport.id == passport_id,
            IncomePassport.worker_id == worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Passport not found")
    if row.revoked_at is None:
        row.revoked_at = utcnow()
        record_audit_event(
            db,
            worker_id=worker.id,
            actor_type="worker",
            event_type="income_passport_revoked",
            resource_type="income_passport",
            resource_id=str(row.id),
        )
        db.commit()
        db.refresh(row)

    return PassportRecordSummary(
        passport_id=row.id,
        period_start=row.period_start,
        period_end=row.period_end,
        currency=row.currency,
        purpose=row.purpose,
        recipient_label=row.recipient_label,
        is_synthetic=row.is_synthetic,
        status="revoked",
        expires_at=utc(row.expires_at),
        revoked_at=utc(row.revoked_at),
        created_at=utc(row.created_at),
    )


def read_shared_passport(db: Session, *, share_token: str) -> SharedPassportOut:
    row = db.scalar(
        select(IncomePassport).where(
            IncomePassport.share_token_hash == _hash_share_token(share_token)
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared passport not found")
    if row.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This income passport has been revoked.")
    if utc(row.expires_at) <= utcnow():
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This income passport has expired.")

    return SharedPassportOut(
        passport_id=row.id,
        purpose=row.purpose,
        recipient_label=row.recipient_label,
        is_synthetic=row.is_synthetic,
        expires_at=utc(row.expires_at),
        created_at=utc(row.created_at),
        preview=PassportPreviewOut.model_validate(row.snapshot_json),
    )
