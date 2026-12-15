"""API tests for CSV import preview/deduplication, upload validation, cash flow, and safe-to-spend."""

from datetime import date, timedelta
from decimal import Decimal


def _setup_worker_and_source(client, auth_id: str):
    worker_resp = client.post(
        "/api/v1/workers",
        json={
            "name": auth_id,
            "external_auth_id": auth_id,
            "preferred_language": "en",
            "categories": [{"category": "delivery"}],
        },
    ).json()
    headers = {"Authorization": f"Bearer {worker_resp['access_token']}"}
    src = client.post(
        "/api/v1/sources",
        headers=headers,
        json={"source_name": "QuickBite", "work_category": "delivery", "connection_type": "csv_import"},
    ).json()
    return worker_resp, headers, src


def test_csv_import_preview_deduplication_and_reimport(client):
    _worker, headers, src = _setup_worker_and_source(client, "csv-worker-1")
    source_id = src["id"]

    # CSV without explicit reference_ids + one intra-file duplicate + one invalid row
    csv_text = (
        "date,gross_amount,incentive_amount,tip_amount,deduction_amount,notes\n"
        "2026-12-08,900.00,100.00,50.00,45.00,Shift A\n"
        "2026-12-08,900.00,100.00,50.00,45.00,Shift A duplicate\n"
        "2026-12-09,800.00,0,20.00,40.00,Shift B\n"
        "2026-12-10,-100.00,0,0,0,Invalid negative row\n"
    )

    preview = client.post(
        "/api/v1/earnings/import/preview",
        headers=headers,
        json={"source_id": source_id, "csv_content": csv_text},
    )
    assert preview.status_code == 200
    pdata = preview.json()
    assert pdata["total_rows"] == 4
    assert pdata["ready_count"] == 2
    assert pdata["duplicate_count"] == 1
    assert pdata["invalid_count"] == 1
    assert Decimal(pdata["total_ready_gross_income"]) == Decimal("1870.00")

    # Commit without confirmation must fail
    unconfirmed = client.post(
        "/api/v1/earnings/import/commit",
        headers=headers,
        json={"source_id": source_id, "csv_content": csv_text, "confirmed": False},
    )
    assert unconfirmed.status_code == 422

    # Confirmed commit inserts the 2 ready rows
    commit1 = client.post(
        "/api/v1/earnings/import/commit",
        headers=headers,
        json={"source_id": source_id, "csv_content": csv_text, "confirmed": True},
    )
    assert commit1.status_code == 201
    c1 = commit1.json()
    assert c1["imported_count"] == 2
    assert c1["skipped_duplicate_count"] == 1
    assert c1["skipped_invalid_count"] == 1
    assert c1["data_provenance"] == "imported"

    # Re-importing the exact same CSV must not double-count any record
    commit2 = client.post(
        "/api/v1/earnings/import/commit",
        headers=headers,
        json={"source_id": source_id, "csv_content": csv_text, "confirmed": True},
    )
    assert commit2.status_code == 201
    c2 = commit2.json()
    assert c2["imported_count"] == 0
    assert c2["skipped_duplicate_count"] == 3  # both previously committed rows + intra-file dup


def test_csv_file_upload_validation_and_access_control(client):
    _w1, headers1, src1 = _setup_worker_and_source(client, "csv-owner")
    _w2, headers2, _src2 = _setup_worker_and_source(client, "csv-other")

    # Non-CSV filename rejected
    bad_ext = client.post(
        "/api/v1/earnings/import/upload-preview",
        headers=headers1,
        data={"source_id": src1["id"]},
        files={"file": ("payouts.txt", b"date,gross\n2026-12-01,500\n", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Valid CSV upload works
    good_upload = client.post(
        "/api/v1/earnings/import/upload-preview",
        headers=headers1,
        data={"source_id": src1["id"]},
        files={"file": ("payouts.csv", b"date,gross\n2026-12-01,500\n", "text/csv")},
    )
    assert good_upload.status_code == 200
    assert good_upload.json()["ready_count"] == 1

    # Other worker cannot import into src1
    forbidden = client.post(
        "/api/v1/earnings/import/preview",
        headers=headers2,
        json={"source_id": src1["id"], "csv_content": "date,gross\n2026-12-01,500\n"},
    )
    assert forbidden.status_code == 403


def test_obligations_edit_cash_flow_and_safe_to_spend_api(client):
    _w, headers, _src = _setup_worker_and_source(client, "plan-worker")
    _w2, headers2, _src2 = _setup_worker_and_source(client, "plan-other")

    due_soon = (date.today() + timedelta(days=3)).isoformat()
    ob = client.post(
        "/api/v1/obligations",
        headers=headers,
        json={
            "title": "Room Rent",
            "category": "rent",
            "amount": "3800.00",
            "due_date": due_soon,
            "is_essential": True,
        },
    )
    assert ob.status_code == 201
    ob_id = ob.json()["id"]

    # Another worker cannot edit this obligation
    assert (
        client.patch(
            f"/api/v1/obligations/{ob_id}",
            headers=headers2,
            json={"amount": "100.00"},
        ).status_code
        == 403
    )

    # Owner adds second obligation + reserve
    client.post(
        "/api/v1/obligations",
        headers=headers,
        json={
            "title": "Bike EMI",
            "category": "emi",
            "amount": "1400.00",
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
            "is_essential": True,
        },
    )
    client.post(
        "/api/v1/reserves",
        headers=headers,
        json={"goal_name": "Emergency Buffer", "target_amount": "1000.00"},
    )

    cf = client.get(
        "/api/v1/summary/cash-flow",
        headers=headers,
        params={
            "opening_available_funds": "4500.00",
            "expected_inflows": "3000.00",
            "inflow_provenance": "estimated",
            "period_days": 7,
        },
    )
    assert cf.status_code == 200
    assert Decimal(cf.json()["expected_outflows"]) == Decimal("5200.00")
    assert Decimal(cf.json()["estimated_closing_funds"]) == Decimal("2300.00")

    sts = client.post(
        "/api/v1/summary/safe-to-spend",
        headers=headers,
        json={
            "available_funds": "4500.00",
            "expected_income": "3000.00",
            "expected_income_provenance": "estimated",
            "period_days": 7,
        },
    )
    assert sts.status_code == 200
    assert Decimal(sts.json()["estimated_safe_to_spend"]) == Decimal("1300.00")
    assert sts.json()["is_shortfall"] is False

    # Mark rent as paid -> essential obligations drop to 1400
    patch_resp = client.patch(
        f"/api/v1/obligations/{ob_id}",
        headers=headers,
        json={"status": "paid"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "paid"

    sts_after = client.post(
        "/api/v1/summary/safe-to-spend",
        headers=headers,
        json={"available_funds": "4500.00", "expected_income": "3000.00", "period_days": 7},
    )
    assert Decimal(sts_after.json()["known_essential_expenses"]) == Decimal("1400.00")
    assert Decimal(sts_after.json()["estimated_safe_to_spend"]) == Decimal("5100.00")


def test_planning_echoes_inputs_and_accounts_for_each_paisa(client):
    _, headers, _ = _setup_worker_and_source(client, "plan-paise")
    url = "/api/v1/summary/safe-to-spend"
    inputs = {"available_funds": "100.01", "period_days": 14, "chosen_reserve": "100.02"}
    baseline = client.post(url, headers=headers, json=inputs).json()
    assert baseline["expected_income"] == "0.00"
    assert baseline["is_shortfall"] and baseline["estimated_shortfall"] == "0.01"
    inputs["expected_income"] = "0.03"
    updated = client.post(url, headers=headers, json=inputs).json()
    assert inputs.items() <= updated.items()
    assert updated["estimated_safe_to_spend"] == "0.02"
    assert not updated["is_shortfall"]
