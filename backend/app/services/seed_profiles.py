"""Idempotent synthetic worker profile seeder (Section 4, 17, 19).

Creates three representative synthetic demo profiles:
1. Ravi Kumar — delivery partner & ride-hailing driver (primary demo persona)
2. Meera Nair — ride-hailing auto/cab driver
3. Arjun Verma — freelance designer/developer
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import (
    ConsentRecord,
    Earning,
    Expense,
    IncomeSource,
    Obligation,
    SavingsGoal,
    Worker,
    WorkerCategory,
)
from app.services.audit import record_audit_event
from app.services.ledger import post_records


def _dt_days_ago(days: int, hour: int = 19) -> datetime:
    base = datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0)
    return base - timedelta(days=days)


def _date_days_ahead(days: int) -> date:
    return date.today() + timedelta(days=days)


DEMO_IDS = ("demo-ravi", "demo-meera", "demo-arjun")


def seed_synthetic_profiles(db: Session) -> list[Worker]:
    """Ensure the 3 synthetic demo worker profiles exist without duplicating records."""
    profiles = [
        {
            "external_auth_id": "demo-ravi",
            "name": "Ravi Kumar (Demo)",
            "preferred_language": "kn",
            "categories": [
                ("delivery", "Food and grocery delivery partner"),
                ("driver", "Part-time ride-hailing driver"),
            ],
            "sources": [
                ("QuickBite Delivery", "delivery", "csv_import"),
                ("CityRide Cabs", "driver", "manual"),
            ],
            "earnings": [
                # Recent 7-day window (days 0..5): 5 active days averaging ~650 INR/day (shock drop)
                (0, 0, "QB-110", "380.00", "40.00", "20.00", "20.00", "imported", "imported"),
                (1, 0, "CR-210", "240.00", "0.00", "10.00", "24.00", "manual", "manual"),
                (0, 1, "QB-111", "560.00", "50.00", "20.00", "28.00", "imported", "imported"),
                (0, 2, "QB-112", "610.00", "40.00", "10.00", "30.00", "imported", "imported"),
                (1, 3, "CR-211", "680.00", "20.00", "10.00", "68.00", "manual", "manual"),
                (0, 5, "QB-113", "620.00", "60.00", "20.00", "31.00", "imported", "imported"),
                # Prior baseline window (days 8..18): 6 active days averaging ~1040 INR/day
                (0, 8, "QB-101", "950.00", "140.00", "40.00", "48.00", "imported", "imported"),
                (1, 10, "CR-201", "980.00", "100.00", "30.00", "98.00", "manual", "manual"),
                (0, 12, "QB-102", "920.00", "150.00", "30.00", "46.00", "imported", "imported"),
                (1, 14, "CR-202", "990.00", "120.00", "20.00", "99.00", "manual", "manual"),
                (0, 16, "QB-103", "960.00", "130.00", "40.00", "48.00", "imported", "imported"),
                (0, 18, "QB-104", "940.00", "110.00", "30.00", "47.00", "imported", "imported"),
            ],
            "expenses": [
                ("Fuel", "220.00", "work_related", 1, "Petrol for delivery shifts"),
                ("Fuel", "260.00", "work_related", 3, "Petrol refill"),
                ("Vehicle maintenance", "450.00", "work_related", 4, "Chain & brake service"),
                ("Mobile data", "299.00", "work_related", 6, "Monthly work data pack"),
                ("Groceries", "680.00", "household", 2, "Home groceries"),
            ],
            "obligations": [
                ("Room Rent", "rent", "3800.00", 5, "monthly", True),
                ("Two-wheeler EMI", "emi", "1400.00", 7, "monthly", True),
            ],
            "reserves": [
                ("Emergency Buffer", "1000.00", "400.00", 30),
            ],
        },
        {
            "external_auth_id": "demo-meera",
            "name": "Meera Nair (Demo)",
            "preferred_language": "ml",
            "categories": [
                ("driver", "Full-time ride-hailing auto/cab driver"),
            ],
            "sources": [
                ("MetroAuto Rides", "driver", "csv_import"),
                ("Direct Airport Trips", "driver", "manual"),
            ],
            "earnings": [
                # Recent window: 3 active days (~1275/day) vs Baseline: 5 active days (~1315/day) -> stable
                (0, 1, "MA-310", "1250.00", "150.00", "50.00", "125.00", "imported", "imported"),
                (0, 3, "MA-311", "1180.00", "100.00", "30.00", "118.00", "imported", "imported"),
                (1, 4, "DA-410", "1200.00", "0.00", "50.00", "0.00", "manual", "manual"),
                (0, 8, "MA-301", "1280.00", "140.00", "40.00", "128.00", "imported", "imported"),
                (0, 10, "MA-302", "1300.00", "120.00", "30.00", "130.00", "imported", "imported"),
                (1, 12, "DA-401", "1260.00", "0.00", "60.00", "0.00", "manual", "manual"),
                (0, 15, "MA-303", "1340.00", "150.00", "40.00", "134.00", "imported", "imported"),
                (0, 18, "MA-304", "1290.00", "130.00", "40.00", "129.00", "imported", "imported"),
            ],
            "expenses": [
                ("CNG / Fuel", "340.00", "work_related", 1, "CNG refill"),
                ("CNG / Fuel", "310.00", "work_related", 3, "CNG refill"),
                ("Permit & Insurance", "600.00", "work_related", 5, "Weekly allocation"),
                ("Electricity Bill", "520.00", "household", 2, "Home electricity"),
            ],
            "obligations": [
                ("Vehicle EMI", "emi", "4200.00", 8, "monthly", True),
                ("Home Rent", "rent", "5500.00", 12, "monthly", True),
            ],
            "reserves": [
                ("Repair & Slow-Week Reserve", "3000.00", "1200.00", 45),
            ],
        },
        {
            "external_auth_id": "demo-arjun",
            "name": "Arjun Verma (Demo)",
            "preferred_language": "hi",
            "categories": [
                ("freelancer", "Independent UI and web developer"),
            ],
            "sources": [
                ("DesignSprint Clients", "freelancer", "manual"),
                ("IndieWeb Retainers", "freelancer", "csv_import"),
            ],
            "earnings": [
                (0, 2, "DS-501", "8500.00", "0.00", "0.00", "0.00", "manual", "manual"),
                (1, 7, "IW-601", "12000.00", "0.00", "0.00", "600.00", "imported", "imported"),
            ],
            "expenses": [
                ("Software subscriptions", "1499.00", "work_related", 4, "Design & cloud tools"),
                ("Broadband internet", "999.00", "work_related", 6, "Home office fiber"),
                ("Household utilities", "1250.00", "household", 3, "Water and groceries"),
            ],
            "obligations": [
                ("Apartment Rent", "rent", "9500.00", 6, "monthly", True),
                ("Internet & Phone Bill", "utility", "1200.00", 10, "monthly", True),
            ],
            "reserves": [
                ("Tax & Client-Delay Buffer", "10000.00", "4500.00", 60),
            ],
        },
    ]

    seeded_workers: list[Worker] = []

    for spec in profiles:
        existing = db.scalar(
            select(Worker).where(Worker.external_auth_id == spec["external_auth_id"])
        )
        if existing is not None:
            if existing.is_synthetic:
                seeded_workers.append(existing)
            continue

        worker = Worker(
            name=spec["name"],
            external_auth_id=spec["external_auth_id"],
            preferred_language=spec["preferred_language"],
            is_synthetic=True,
        )
        db.add(worker)
        db.flush()

        for cat_code, desc in spec["categories"]:
            db.add(
                WorkerCategory(
                    worker_id=worker.id,
                    category=cat_code,
                    description=desc,
                )
            )

        sources: list[IncomeSource] = []
        for s_name, s_cat, conn_type in spec["sources"]:
            src = IncomeSource(
                worker_id=worker.id,
                source_name=s_name,
                work_category=s_cat,
                connection_type=conn_type,
                connection_status="active",
            )
            db.add(src)
            db.flush()
            sources.append(src)

            db.add(
                ConsentRecord(
                    worker_id=worker.id,
                    data_source=s_name,
                    purpose="Track multi-source gig earnings for net-income calculation (synthetic demo)",
                    data_categories=["earnings", "deductions", "payout_dates"],
                    consent_status="granted",
                )
            )

        records = []
        for src_idx, days_ago, ref_id, gross, inc, tip, ded, ver_status, prov in spec["earnings"]:
            records.append(
                Earning(
                    worker_id=worker.id,
                    source_id=sources[src_idx].id,
                    gross_amount=Decimal(gross),
                    incentive_amount=Decimal(inc),
                    tip_amount=Decimal(tip),
                    deduction_amount=Decimal(ded),
                    currency="INR",
                    earned_at=_dt_days_ago(days_ago),
                    payout_at=_dt_days_ago(max(0, days_ago - 1), hour=11),
                    reference_id=ref_id,
                    verification_status=ver_status,
                    data_provenance=prov,
                    notes="Synthetic demo earning record",
                )
            )

        for cat, amt, exp_type, days_ago, desc in spec["expenses"]:
            records.append(
                Expense(
                    worker_id=worker.id,
                    category=cat,
                    amount=Decimal(amt),
                    currency="INR",
                    expense_type=exp_type,
                    spent_at=_dt_days_ago(days_ago, hour=15),
                    source="manual",
                    data_provenance="manual",
                    description=desc,
                )
            )

        post_records(db, worker, records, recorded_via="demo_seed")
        for title, cat, amt, days_ahead, freq, essential in spec["obligations"]:
            db.add(
                Obligation(
                    worker_id=worker.id,
                    title=title,
                    category=cat,
                    amount=Decimal(amt),
                    currency="INR",
                    due_date=_date_days_ahead(days_ahead),
                    frequency=freq,
                    is_essential=essential,
                    status="upcoming",
                )
            )

        for goal_name, target, current, days_ahead in spec["reserves"]:
            db.add(
                SavingsGoal(
                    worker_id=worker.id,
                    goal_name=goal_name,
                    target_amount=Decimal(target),
                    current_amount=Decimal(current),
                    currency="INR",
                    target_date=_date_days_ahead(days_ahead),
                )
            )

        record_audit_event(
            db,
            worker_id=worker.id,
            actor_type="system",
            event_type="seed_synthetic_profile",
            resource_type="worker",
            resource_id=str(worker.id),
            event_metadata={"external_auth_id": worker.external_auth_id, "is_synthetic": True},
        )
        seeded_workers.append(worker)

    db.commit()
    for w in seeded_workers:
        db.refresh(w)
    return seeded_workers
