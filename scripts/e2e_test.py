"""Comprehensive End-to-End (E2E) Test Suite for LearnGuard.

Covers:
1. Clean Database Lifecycle (P6-05: migration, schema, seed, backup/restore, audit triggers).
2. Live Backend API Endpoints (Auth, RBAC, Cohorts, Predictions, Briefs, Reviews, Decisions, Interventions, Audit).
3. Next.js Frontend Proxy API (Cohorts, Predictions, Briefs, Interventions).
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from learnguard.contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    RiskFactor,
    RiskPrediction,
    StudentKey,
)
from learnguard.db import connect, init_db, insert_predictions


def log_step(name: str) -> None:
    print(f"\n[E2E] === {name} ===")


def assert_true(condition: bool, msg: str) -> None:
    if not condition:
        print(f"  FAILED: {msg}")
        raise AssertionError(msg)
    print(f"  OK: {msg}")


def test_clean_db_lifecycle() -> None:
    log_step("1. Clean DB Lifecycle & Security Triggers (P6-05)")
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_db = Path(tmp_dir) / "e2e_clean.db"
        backup_db = Path(tmp_dir) / "e2e_backup.db"

        # 1.1 Init DB
        init_db(str(test_db))
        assert_true(test_db.exists(), f"Clean DB created at {test_db}")

        with connect(test_db) as conn:
            tables = {
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            expected_tables = {
                "model_versions",
                "feature_snapshots",
                "prediction_runs",
                "risk_predictions",
                "risk_factors",
                "advisor_briefs",
                "advisor_reviews",
                "case_decisions",
                "interventions",
                "follow_ups",
                "audit_events",
            }
            assert_true(
                expected_tables.issubset(tables),
                f"All 11 schema tables verified present: {tables}",
            )

        # 1.2 Seed demo prediction
        demo_key = StudentKey("synthetic-001", "DEMO", "2026J")
        demo_pred = RiskPrediction(
            prediction_id="pred-synthetic-demo-001",
            student_key=demo_key,
            cutoff_day=CUTOFF_DAY,
            status="READY",
            risk_score=0.73,
            predicted_label=1,
            threshold=0.55,
            model_version="SYNTHETIC-DEMO-NO-MODEL",
            feature_snapshot_id="snap-synthetic-demo-001",
            risk_factors=[
                RiskFactor(
                    "vle_total_clicks",
                    12,
                    0.18,
                    "ev-synthetic-demo-001",
                    ["snap-synthetic-demo-001"],
                )
            ],
            limitations=["Dữ liệu giả để kiểm tra giao diện"],
            is_demo=True,
        )
        demo_manifest = {
            "model_version": demo_pred.model_version,
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "artifact": None,
            "demo_only": True,
        }
        with connect(test_db) as db:
            insert_predictions(
                db,
                [demo_pred],
                demo_manifest,
                "run-synthetic-demo-001",
                "seed-synthetic-demo-v1",
                "e2e-seed-request",
            )
        with connect(test_db) as conn:
            pred_count = conn.execute("SELECT count(*) FROM risk_predictions").fetchone()[0]
            assert_true(pred_count > 0, f"Demo seed created {pred_count} prediction(s)")

            audit_count = conn.execute("SELECT count(*) FROM audit_events").fetchone()[0]
            assert_true(audit_count > 0, f"Demo seed produced {audit_count} audit event(s)")

            # 1.3 Verify Audit Triggers (Append-only immutability)
            try:
                conn.execute("DELETE FROM audit_events")
                trigger_ok = False
            except sqlite3.DatabaseError:
                trigger_ok = True
            assert_true(trigger_ok, "Audit trigger blocked DELETE attempt (append-only)")

            try:
                conn.execute("UPDATE audit_events SET action='hacked'")
                trigger_update_ok = False
            except sqlite3.DatabaseError:
                trigger_update_ok = True
            assert_true(trigger_update_ok, "Audit trigger blocked UPDATE attempt (append-only)")

        # 1.4 Backup and Restore
        src = sqlite3.connect(test_db)
        dst = sqlite3.connect(backup_db)
        src.backup(dst)
        dst.close()
        src.close()
        assert_true(backup_db.exists(), f"SQLite backup succeeded: {backup_db}")

        with connect(backup_db) as bkp:
            restored_preds = bkp.execute("SELECT count(*) FROM risk_predictions").fetchone()[0]
        assert_true(
            restored_preds == pred_count,
            f"Restored DB has matching prediction count: {restored_preds}",
        )


def test_live_backend_api(base_url: str, advisor_token: str, admin_token: str) -> None:
    log_step("2. Live Backend API End-to-End Workflow")
    base = base_url.rstrip("/")
    headers_advisor = {
        "Authorization": f"Bearer {advisor_token}",
        "X-Actor-ID": "advisor-e2e-suite",
        "X-Actor-Role": "advisor",
    }
    headers_admin = {"Authorization": f"Bearer {admin_token}"}

    # 2.1 Health check
    res = requests.get(f"{base}/health", timeout=5)
    assert_true(
        res.status_code == 200, f"GET /health -> 200 (database status={res.json().get('database')})"
    )

    # 2.2 Auth Guard & RBAC
    res = requests.get(f"{base}/api/v1/cohorts", timeout=5)
    assert_true(res.status_code == 401, "GET /api/v1/cohorts without token -> 401 Unauthorized")

    res = requests.get(f"{base}/api/v1/audit-events", headers=headers_advisor, timeout=5)
    assert_true(
        res.status_code == 403, "GET /api/v1/audit-events with advisor token -> 403 Forbidden"
    )

    res = requests.get(f"{base}/api/v1/audit-events", headers=headers_admin, timeout=5)
    assert_true(res.status_code == 200, "GET /api/v1/audit-events with admin token -> 200 OK")

    # 2.3 Cohort Discovery
    res = requests.get(f"{base}/api/v1/cohorts", headers=headers_advisor, timeout=5)
    assert_true(res.status_code == 200, "GET /api/v1/cohorts -> 200 OK")
    cohorts = res.json()["items"]
    assert_true(len(cohorts) > 0, f"Found {len(cohorts)} cohort(s)")

    target_cohort = cohorts[0]["cohort_id"]
    print(f"  Selected target cohort: {target_cohort}")

    # 2.4 Query Predictions & Summary with Sorting
    res = requests.get(
        f"{base}/api/v1/cohorts/{target_cohort}/predictions",
        headers=headers_advisor,
        timeout=10,
    )
    assert_true(res.status_code == 200, f"GET predictions for cohort {target_cohort} -> 200 OK")
    raw_data = res.json()
    assert_true(raw_data.get("count", 0) > 0, f"Raw predictions count={raw_data.get('count')}")

    # Test sorting by risk_score desc
    res = requests.get(
        f"{base}/api/v1/cohorts/{target_cohort}/predictions/summary?page=1&page_size=10&sort_by=risk_score&sort_dir=desc",
        headers=headers_advisor,
        timeout=10,
    )
    assert_true(res.status_code == 200, "GET predictions sorted by risk_score desc -> 200 OK")
    data = res.json()
    items = data["items"]
    assert_true(len(items) > 0, f"Retrieved {len(items)} predictions, total={data['total']}")

    # Test sorting by id_student asc
    res_sorted_id = requests.get(
        f"{base}/api/v1/cohorts/{target_cohort}/predictions/summary?page=1&page_size=10&sort_by=id_student&sort_dir=asc",
        headers=headers_advisor,
        timeout=10,
    )
    assert_true(
        res_sorted_id.status_code == 200, "GET predictions sorted by id_student asc -> 200 OK"
    )
    items_id = res_sorted_id.json()["items"]
    assert_true(len(items_id) > 0, "Retrieved predictions with id_student asc sort")

    # Test invalid sort rejection
    res_bad_sort = requests.get(
        f"{base}/api/v1/cohorts/{target_cohort}/predictions/summary?sort_by=malicious",
        headers=headers_advisor,
        timeout=10,
    )
    assert_true(
        res_bad_sort.status_code == 422, "Invalid sort_by rejected with 422 Unprocessable Entity"
    )

    unreviewed = [p for p in items if not p.get("has_brief")]
    target_pred = unreviewed[0] if unreviewed else items[0]
    pred_id = target_pred["prediction_id"]
    # Do not emit identifiers or individual risk scores into test logs.
    print("  Selected a prediction for workflow checks (record details omitted)")

    # 2.5 Query Single Prediction Detail & Enriched Risk Factors
    res = requests.get(
        f"{base}/api/v1/risk-predictions/{pred_id}", headers=headers_advisor, timeout=5
    )
    assert_true(res.status_code == 200, "GET prediction detail -> 200 OK")
    pred_detail = res.json()
    assert_true(
        pred_detail["cutoff_day"] == CUTOFF_DAY, f"Cutoff day is verified to be {CUTOFF_DAY}"
    )
    assert_true("risk_factors" in pred_detail, "Risk factors list present in response")

    # Test enriched evidence endpoint
    res_ev = requests.get(
        f"{base}/api/v1/risk-predictions/{pred_id}/evidence", headers=headers_advisor, timeout=5
    )
    assert_true(
        res_ev.status_code == 200, "GET /api/v1/risk-predictions/{pred_id}/evidence -> 200 OK"
    )
    ev_data = res_ev.json()
    assert_true(
        "items" in ev_data and len(ev_data["items"]) > 0,
        "Enriched evidence returned non-empty list",
    )
    first_ev = ev_data["items"][0]
    assert_true(
        "source_table" in first_ev and "unit" in first_ev,
        f"Evidence enriched: table={first_ev.get('source_table')}, unit={first_ev.get('unit')}",
    )

    # 2.6 Brief Generation & Fallback
    res = requests.post(
        f"{base}/api/v1/risk-predictions/{pred_id}/advisor-briefs",
        headers=headers_advisor,
        timeout=10,
    )
    assert_true(
        res.status_code in {200, 201},
        f"Generate advisor brief -> {res.status_code} ({res.json().get('status')})",
    )
    brief = res.json()
    brief_id = brief["brief_id"]
    current_version = brief["version"]

    # 2.7 Optimistic Concurrency Control (Version Conflict)
    stale_review = {
        "base_version": current_version - 1 if current_version > 1 else 999,
        "decision": "edit",
        "reason": "Test conflict",
        "edited_text": "Conflict test",
    }
    res = requests.post(
        f"{base}/api/v1/advisor-briefs/{brief_id}/reviews",
        json=stale_review,
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(
        res.status_code == 409, "Review with stale version correctly rejected with 409 Conflict"
    )

    # 2.8 Review Brief (Edit & Approve)
    revised_content = "Khuyến nghị liên hệ trực tiếp sinh viên trước tuần 4 (E2E Verified)."
    edit_review = {
        "base_version": current_version,
        "decision": "edit",
        "reason": "Advisor added personalized guidance",
        "edited_text": revised_content,
    }
    res = requests.post(
        f"{base}/api/v1/advisor-briefs/{brief_id}/reviews",
        json=edit_review,
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 201, "Submitted 'edit' review -> 201 Created")

    # Refresh brief to get new version and verify revised_text
    res = requests.get(
        f"{base}/api/v1/risk-predictions/{pred_id}/advisor-briefs",
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 200, "Refreshed brief -> 200 OK")
    refreshed = res.json()
    new_version = refreshed["version"]
    assert_true(new_version == current_version + 1, f"Brief version incremented to {new_version}")
    assert_true(
        refreshed.get("revised_text") == revised_content,
        "Verified revised_text is stored and returned",
    )

    approve_review = {
        "base_version": new_version,
        "decision": "approve",
        "reason": "Phê duyệt nội dung đã hiệu chỉnh",
    }
    res = requests.post(
        f"{base}/api/v1/advisor-briefs/{brief_id}/reviews",
        json=approve_review,
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 201, "Submitted 'approve' review -> 201 Created")

    # 2.9 Case Decision Lifecycle
    case_payload = {
        "disposition": "intervene",
        "reason": "Sinh viên có nguy cơ cao trong tuần 4, cần liên hệ gấp.",
        "action_owner": "advisor",
        "follow_up_day": "2026-11-05",
    }
    res = requests.post(
        f"{base}/api/v1/risk-predictions/{pred_id}/case-decisions",
        json=case_payload,
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 201, "Created case decision (intervene) -> 201 Created")
    decision_id = res.json()["decision_id"]

    # 2.10 Interventions & Follow-ups
    int_payload = {
        "action": "Đặt lịch tư vấn 1-1 với cố vấn học tập",
        "owner": "advisor",
    }
    res = requests.post(
        f"{base}/api/v1/case-decisions/{decision_id}/interventions",
        json=int_payload,
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 201, "Created intervention plan -> 201 Created")
    intervention_id = res.json()["intervention_id"]

    follow_up_payload = {
        "note": "Đã gửi email hẹn lịch gặp qua Google Meet ngày 04/11.",
    }
    res = requests.post(
        f"{base}/api/v1/interventions/{intervention_id}/follow-ups",
        json=follow_up_payload,
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 201, "Added follow-up note to intervention -> 201 Created")

    # Verify interventions list
    res = requests.get(
        f"{base}/api/v1/risk-predictions/{pred_id}/interventions",
        headers=headers_advisor,
        timeout=5,
    )
    assert_true(res.status_code == 200, "List interventions -> 200 OK")
    all_ints = res.json()["items"]
    assert_true(
        any(i["intervention_id"] == intervention_id for i in all_ints),
        "Verified created intervention is in list",
    )

    # 2.11 Audit Log Verification (Admin)
    res = requests.get(f"{base}/api/v1/audit-events", headers=headers_admin, timeout=5)
    assert_true(res.status_code == 200, "Audit events retrieved by admin -> 200 OK")
    events = res.json()["items"]
    actions = {e["action"] for e in events}
    print(f"  Audit log contains {len(events)} events. Actions present: {sorted(actions)}")
    for expected_action in [
        "brief.reviewed",
        "case.decided",
        "intervention.created",
        "follow_up.created",
    ]:
        assert_true(expected_action in actions, f"Audit trail recorded action '{expected_action}'")

    # 2.12 Metrics Verification (Admin)
    res = requests.get(f"{base}/api/v1/metrics", headers=headers_admin, timeout=5)
    assert_true(res.status_code == 200, "System metrics endpoint -> 200 OK")
    metrics = res.json()
    assert_true("predictions" in metrics and "reviews" in metrics, "Metrics structure valid")
    print(f"  Summary metrics fields verified: {sorted(metrics)}")


def test_nextjs_frontend_routes(web_url: str) -> None:
    log_step("3. Next.js Frontend Web & Proxy API Verification")
    base = web_url.rstrip("/")

    # 3.1 Web UI root
    res = requests.get(f"{base}/", timeout=5)
    assert_true(res.status_code == 200, "GET / (Dashboard Page) -> 200 OK")

    # 3.2 Proxy /api/cohorts
    res = requests.get(f"{base}/api/cohorts", timeout=5)
    assert_true(res.status_code == 200, "GET /api/cohorts (Next.js Proxy) -> 200 OK")
    cohorts = res.json().get("items", [])
    assert_true(len(cohorts) > 0, f"Next.js proxy returned {len(cohorts)} cohort(s)")

    target_cohort = cohorts[0]["cohort_id"]

    # 3.3 Proxy /api/cohorts/[cohortId]/predictions
    res = requests.get(
        f"{base}/api/cohorts/{target_cohort}/predictions?page=1&page_size=5", timeout=5
    )
    assert_true(
        res.status_code == 200,
        f"GET /api/cohorts/{target_cohort}/predictions (Next.js Proxy) -> 200 OK",
    )
    predictions = res.json().get("items", [])
    assert_true(len(predictions) > 0, f"Retrieved {len(predictions)} predictions via Next.js proxy")

    target_pred_id = predictions[0]["prediction_id"]

    # 3.4 Proxy /api/predictions/[id]
    res = requests.get(f"{base}/api/predictions/{target_pred_id}", timeout=5)
    assert_true(
        res.status_code == 200, f"GET /api/predictions/{target_pred_id} (Next.js Proxy) -> 200 OK"
    )

    # 3.5 Proxy /api/predictions/[id]/evidence
    res = requests.get(f"{base}/api/predictions/{target_pred_id}/evidence", timeout=5)
    assert_true(
        res.status_code == 200,
        f"GET /api/predictions/{target_pred_id}/evidence (Next.js Proxy) -> 200 OK",
    )
    ev_items = res.json().get("items", [])
    assert_true(
        len(ev_items) > 0, f"Next.js evidence proxy returned {len(ev_items)} enriched items"
    )

    # 3.5 Check Students page
    res = requests.get(f"{base}/students", timeout=5)
    assert_true(res.status_code == 200, "GET /students -> 200 OK")

    # 3.6 Check Assistant page
    res = requests.get(f"{base}/assistant", timeout=5)
    assert_true(res.status_code == 200, "GET /assistant -> 200 OK")


def main() -> None:
    load_dotenv()
    print("==================================================")
    print("     LearnGuard Complete E2E Verification Suite   ")
    print("==================================================")
    t0 = time.time()

    api_url = os.getenv("LEARNGUARD_API_URL", "http://127.0.0.1:5000")
    advisor_token = os.getenv("LEARNGUARD_ADVISOR_TOKEN")
    admin_token = os.getenv("LEARNGUARD_ADMIN_TOKEN")
    if not advisor_token or not admin_token:
        raise RuntimeError("Set LEARNGUARD_ADVISOR_TOKEN and LEARNGUARD_ADMIN_TOKEN before E2E")
    web_url = os.getenv("LEARNGUARD_WEB_URL", "http://localhost:3000")

    # Step 1: Clean DB lifecycle
    test_clean_db_lifecycle()

    # Step 2: Live Backend API workflow
    test_live_backend_api(api_url, advisor_token, admin_token)

    # Step 3: Next.js Frontend Web & Proxy API
    test_nextjs_frontend_routes(web_url)

    elapsed = time.time() - t0
    print("\n==================================================")
    print(f"  ALL E2E TESTS PASSED SUCCESSFULLY! ({elapsed:.2f}s)  ")
    print("==================================================")


if __name__ == "__main__":
    main()
