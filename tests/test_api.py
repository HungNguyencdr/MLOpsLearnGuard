import os
import sqlite3
import tempfile
import unittest
from math import nan
from pathlib import Path
from unittest import mock

from provenance_fixtures import with_verified_provenance

from learnguard.api import create_app
from learnguard.contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    RiskFactor,
    RiskPrediction,
    StudentKey,
)
from learnguard.db import connect, insert_predictions


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.orig_provider = os.environ.get("LEARNGUARD_LLM_PROVIDER")
        os.environ["LEARNGUARD_LLM_PROVIDER"] = "none"
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "test.db"
        self.app = create_app(
            {
                "TESTING": True,
                "ENVIRONMENT": "development",
                "AUTH_MODE": "token",
                "DB_PATH": str(self.db_path),
                "ADMIN_TOKEN": "admin-test",
                "ADVISOR_TOKEN": "advisor-test",
            }
        )
        self.client = self.app.test_client()
        self.advisor = {"Authorization": "Bearer advisor-test"}
        self.admin = {"Authorization": "Bearer admin-test"}
        prediction = RiskPrediction(
            prediction_id="pred-1",
            student_key=StudentKey("s-1", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="test-v1",
            feature_snapshot_id="snap-1",
            risk_score=0.7,
            threshold=0.5,
            predicted_label=1,
            risk_factors=[RiskFactor("vle_total_clicks", 12, 0.2, "ev-1")],
            limitations=["Day 27 only"],
            shap={
                "explained_class": "at_risk",
                "output_space": "raw",
                "base_value": 0.35,
                "contribution_scope": "all_features",
            },
        )
        prediction, snapshots = with_verified_provenance(prediction)
        with connect(self.db_path) as db:
            insert_predictions(
                db,
                [prediction],
                {"model_version": "test-v1", "feature_schema_version": FEATURE_SCHEMA_VERSION},
                "run-1",
                "run-key-1",
                "request-1",
                snapshots=snapshots,
            )

    def tearDown(self):
        if self.orig_provider is not None:
            os.environ["LEARNGUARD_LLM_PROVIDER"] = self.orig_provider
        else:
            os.environ.pop("LEARNGUARD_LLM_PROVIDER", None)
        self.temp.cleanup()

    def test_auth_and_brief_review_case_audit(self):
        path = "/api/v1/risk-predictions/pred-1"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(
            self.client.get("/api/v1/audit-events", headers=self.advisor).status_code, 403
        )
        self.assertEqual(self.client.get(path, headers=self.advisor).json["risk_score"], 0.7)
        invalid_scheme = self.client.get(path, headers={"Authorization": "advisor-test"})
        self.assertEqual(invalid_scheme.status_code, 401)
        create = self.client.post(path + "/advisor-briefs", headers=self.advisor)
        self.assertEqual(create.status_code, 201)
        brief = create.json
        self.assertEqual(brief["status"], "BRIEF_FALLBACK")
        self.assertEqual(
            self.client.post(path + "/advisor-briefs", headers=self.advisor).status_code, 200
        )
        brief_id = brief["brief_id"]
        review_path = f"/api/v1/advisor-briefs/{brief_id}/reviews"
        body = {
            "base_version": 1,
            "decision": "edit",
            "reason": "clarify",
            "edited_text": "Edited by advisor",
        }
        self.assertEqual(
            self.client.post(review_path, json=body, headers=self.advisor).status_code, 201
        )
        self.assertEqual(
            self.client.post(review_path, json=body, headers=self.advisor).status_code, 409
        )
        refreshed = self.client.get(path + "/advisor-briefs", headers=self.advisor).json
        self.assertEqual(refreshed["version"], 2)
        self.assertEqual(
            self.client.post(
                review_path,
                json={"base_version": 2, "decision": "approve", "reason": "checked"},
                headers=self.advisor,
            ).status_code,
            201,
        )
        case_path = path + "/case-decisions"
        self.assertEqual(
            self.client.post(
                case_path,
                json={"disposition": "intervene", "reason": "review"},
                headers=self.advisor,
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                case_path, json={"disposition": "monitor", "reason": "review"}, headers=self.advisor
            ).status_code,
            201,
        )
        events = self.client.get("/api/v1/audit-events", headers=self.admin).json["items"]
        self.assertEqual(len(events), 5)
        metrics = self.client.get("/api/v1/metrics", headers=self.admin).json
        self.assertEqual(metrics["predictions"]["READY"], 1)
        self.assertEqual(metrics["briefs"]["BRIEF_FALLBACK"], 1)
        self.assertEqual(metrics["reviews"]["edit"], 1)
        self.assertEqual(metrics["reviews"]["approve"], 1)
        history = self.client.get(case_path, headers=self.advisor).json["items"]
        self.assertEqual(history[0]["disposition"], "monitor")
        self.assertEqual(
            self.client.post(
                f"/api/v1/case-decisions/{history[0]['decision_id']}/interventions",
                json={"action": "Contact advisor", "owner": "advisor"},
                headers=self.advisor,
            ).status_code,
            422,
        )
        intervene = self.client.post(
            case_path,
            json={
                "disposition": "intervene",
                "reason": "advisor reviewed",
                "action_owner": "advisor",
            },
            headers=self.advisor,
        )
        self.assertEqual(intervene.status_code, 201)
        created = self.client.post(
            f"/api/v1/case-decisions/{intervene.json['decision_id']}/interventions",
            json={"action": "Offer office hours", "owner": "advisor"},
            headers=self.advisor,
        )
        self.assertEqual(created.status_code, 201)
        intervention_id = created.json["intervention_id"]
        self.assertEqual(
            self.client.post(
                f"/api/v1/interventions/{intervention_id}/follow-ups",
                json={"note": "Meeting planned"},
                headers=self.advisor,
            ).status_code,
            201,
        )
        interventions = self.client.get(path + "/interventions", headers=self.advisor).json["items"]
        self.assertEqual(interventions[0]["intervention_id"], intervention_id)
        refreshed = self.client.get(path + "/advisor-briefs", headers=self.advisor).json
        self.assertEqual(refreshed["latest_review"]["decision"], "approve")
        self.assertEqual(refreshed["revised_text"], "Edited by advisor")
        with connect(self.db_path) as db, self.assertRaises(sqlite3.DatabaseError):
            db.execute("DELETE FROM audit_events")
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_malformed_request_and_idempotency(self):
        with connect(self.db_path) as db:
            self.assertTrue(
                db.execute(
                    "SELECT 1 FROM prediction_runs WHERE idempotency_key='run-key-1'"
                ).fetchone()
            )
            self.assertFalse(
                insert_predictions(
                    db, [], {"model_version": "test-v1"}, "run-retry", "run-key-1", "request-retry"
                )
            )
            self.assertEqual(db.execute("SELECT COUNT(*) FROM prediction_runs").fetchone()[0], 1)
        self.assertEqual(
            self.client.post(
                "/api/v1/risk-predictions/pred-1/case-decisions", json={}, headers=self.advisor
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/risk-predictions/pred-1/case-decisions",
                data="not json",
                headers=self.advisor,
            ).status_code,
            400,
        )

    def test_invalid_json_value_rolls_back_import(self):
        original = RiskPrediction(
            prediction_id="pred-invalid",
            student_key=StudentKey("s-2", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="notebook-test",
            feature_snapshot_id="snap-invalid",
            risk_score=0.7,
            threshold=0.5,
            predicted_label=1,
            risk_factors=[RiskFactor("assess_cma_avg_score", nan, 0.2, "ev-invalid")],
        )
        with self.assertRaises(ValueError), connect(self.db_path) as db:
            insert_predictions(
                db,
                [original],
                {
                    "model_version": "notebook-test",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-invalid",
                "run-key-invalid",
                "request-invalid",
            )
        with connect(self.db_path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM prediction_runs").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM risk_predictions").fetchone()[0], 1)

    def test_idempotency_key_cannot_silently_switch_dataset(self):
        first_manifest = {
            "model_version": "model-idem-v1",
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "inference_dataset_sha256": "a" * 64,
        }
        with connect(self.db_path) as db:
            self.assertTrue(
                insert_predictions(db, [], first_manifest, "run-idem", "manual-key", "req-1")
            )
        second_manifest = {**first_manifest, "inference_dataset_sha256": "b" * 64}
        with self.assertRaisesRegex(ValueError, "different dataset"), connect(self.db_path) as db:
            insert_predictions(db, [], second_manifest, "run-idem-2", "manual-key", "req-2")

    def test_database_incident_and_recovery(self):
        original = self.app.config["DB_PATH"]
        self.app.config["DB_PATH"] = str(Path(self.temp.name) / "missing-directory" / "db.sqlite")
        self.assertEqual(self.client.get("/health").status_code, 503)
        self.app.config["DB_PATH"] = original
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_cohort_list_and_summary_endpoint(self):
        # Auth check
        self.assertEqual(self.client.get("/api/v1/cohorts").status_code, 401)
        self.assertEqual(
            self.client.get("/api/v1/cohorts/AAA|2014J/predictions/summary").status_code, 401
        )

        # Cohort list
        cohorts_res = self.client.get("/api/v1/cohorts", headers=self.advisor)
        self.assertEqual(cohorts_res.status_code, 200)
        cohorts_data = cohorts_res.json
        self.assertIn("items", cohorts_data)
        self.assertEqual(cohorts_data["count"], 1)
        self.assertEqual(cohorts_data["items"][0]["cohort_id"], "AAA|2014J")
        self.assertEqual(cohorts_data["items"][0]["code_module"], "AAA")
        self.assertEqual(cohorts_data["items"][0]["code_presentation"], "2014J")

        # Predictions summary
        summary_res = self.client.get(
            "/api/v1/cohorts/AAA|2014J/predictions/summary?page=1&page_size=10",
            headers=self.advisor,
        )
        self.assertEqual(summary_res.status_code, 200)
        summary = summary_res.json
        self.assertEqual(summary["total"], 1)
        self.assertEqual(summary["page"], 1)
        self.assertEqual(len(summary["items"]), 1)
        self.assertEqual(summary["items"][0]["student_key"]["id_student"], "s-1")
        self.assertEqual(summary["items"][0]["risk_score"], 0.7)
        self.assertEqual(summary["stats"]["total"], 1)
        self.assertEqual(summary["stats"]["ready_count"], 1)
        self.assertEqual(summary["stats"]["high_risk_count"], 1)

        # Search filter
        search_res = self.client.get(
            "/api/v1/cohorts/AAA|2014J/predictions/summary?search=nonexistent",
            headers=self.advisor,
        )
        self.assertEqual(search_res.status_code, 200)
        self.assertEqual(search_res.json["total"], 0)
        self.assertEqual(len(search_res.json["items"]), 0)

        # Sorting test
        sort_res = self.client.get(
            "/api/v1/cohorts/AAA|2014J/predictions/summary?sort_by=risk_score&sort_dir=asc",
            headers=self.advisor,
        )
        self.assertEqual(sort_res.status_code, 200)
        self.assertEqual(sort_res.json["total"], 1)

        # Invalid sort rejected with 422
        invalid_sort = self.client.get(
            "/api/v1/cohorts/AAA|2014J/predictions/summary?sort_by=hacked",
            headers=self.advisor,
        )
        self.assertEqual(invalid_sort.status_code, 422)

    def test_enriched_evidence_and_actor_identity(self):
        # Enriched evidence endpoint
        evidence_res = self.client.get(
            "/api/v1/risk-predictions/pred-1/evidence",
            headers=self.advisor,
        )
        self.assertEqual(evidence_res.status_code, 200)
        data = evidence_res.json
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 1)
        item = data["items"][0]
        self.assertEqual(item["feature"], "vle_total_clicks")
        self.assertEqual(item["source_table"], "studentVle + vle")
        self.assertEqual(item["unit"], "lượt")
        self.assertEqual(item["risk_direction"], "increases_risk")

        # Client supplied role/actor headers cannot override token identity or role.
        headers = {
            "Authorization": "Bearer advisor-test",
            "X-Actor-ID": "advisor-specific-123",
            "X-Actor-Role": "admin",
        }
        res = self.client.post(
            "/api/v1/risk-predictions/pred-1/case-decisions",
            json={"disposition": "monitor", "reason": "test actor audit"},
            headers=headers,
        )
        self.assertEqual(res.status_code, 201)
        audit_events = self.client.get("/api/v1/audit-events", headers=self.admin).json["items"]
        latest = audit_events[0]
        self.assertEqual(latest["actor_id"], "shared-advisor-credential")
        self.assertEqual(latest["actor_role"], "advisor")
        self.assertEqual(self.client.get("/api/v1/audit-events", headers=headers).status_code, 403)

    def test_production_requires_distinct_strong_tokens(self):
        with self.assertRaisesRegex(RuntimeError, "only in local/development"):
            create_app(
                {
                    "TESTING": False,
                    "ENVIRONMENT": "production",
                    "AUTH_MODE": "token",
                    "DB_PATH": str(self.db_path),
                    "ADMIN_TOKEN": "a" * 40,
                    "ADVISOR_TOKEN": "b" * 40,
                }
            )
        with self.assertRaisesRegex(RuntimeError, "at least 32 characters"):
            create_app(
                {
                    "TESTING": False,
                    "ENVIRONMENT": "development",
                    "AUTH_MODE": "token",
                    "DB_PATH": str(self.db_path),
                    "ADMIN_TOKEN": "change-me-admin",
                    "ADVISOR_TOKEN": "advisor-short",
                }
            )
        strong = "a" * 40
        with self.assertRaisesRegex(RuntimeError, "must be different"):
            create_app(
                {
                    "TESTING": False,
                    "ENVIRONMENT": "development",
                    "AUTH_MODE": "token",
                    "DB_PATH": str(self.db_path),
                    "ADMIN_TOKEN": strong,
                    "ADVISOR_TOKEN": strong,
                }
            )

    def test_schema_errors_missing_records_and_repeat_policy(self):
        missing = self.client.get("/api/v1/risk-predictions/absent", headers=self.advisor)
        self.assertEqual(missing.status_code, 404)
        self.assertIn("request_id", missing.json)
        self.assertEqual(
            self.client.get(
                "/api/v1/cohorts/AAA|2014J/predictions/summary?page=invalid",
                headers=self.advisor,
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/risk-predictions/pred-1/case-decisions",
                json={"disposition": "monitor", "reason": "ok", "unexpected": True},
                headers=self.advisor,
            ).status_code,
            422,
        )
        first = self.client.post(
            "/api/v1/risk-predictions/pred-1/case-decisions",
            json={"disposition": "intervene", "reason": "review", "action_owner": "advisor"},
            headers=self.advisor,
        )
        second = self.client.post(
            "/api/v1/risk-predictions/pred-1/case-decisions",
            json={"disposition": "intervene", "reason": "review", "action_owner": "advisor"},
            headers=self.advisor,
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json["decision_id"], second.json["decision_id"])
        intervention_url = f"/api/v1/case-decisions/{first.json['decision_id']}/interventions"
        created = self.client.post(
            intervention_url,
            json={"action": "Office hours", "owner": "advisor"},
            headers=self.advisor,
        )
        repeated = self.client.post(
            intervention_url,
            json={"action": "Office hours", "owner": "advisor"},
            headers=self.advisor,
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(repeated.status_code, 201)
        self.assertNotEqual(created.json["intervention_id"], repeated.json["intervention_id"])

    def test_input_size_limits(self):
        limit = self.app.config["MAX_CONTENT_LENGTH"]
        self.assertGreaterEqual(limit, 1024)
        case_path = "/api/v1/risk-predictions/pred-1/case-decisions"

        # Above the HTTP body ceiling the request is refused before any field is read.
        oversized = self.client.post(
            case_path,
            json={"disposition": "monitor", "reason": "x" * (limit + 1024)},
            headers=self.advisor,
        )
        self.assertEqual(oversized.status_code, 413)
        self.assertEqual(oversized.json["error"], "payload_too_large")
        self.assertTrue(oversized.headers.get("X-Request-ID"))

        # One field above its own cap is rejected without storing a row.
        too_long_reason = self.client.post(
            case_path,
            json={"disposition": "monitor", "reason": "x" * 2001},
            headers=self.advisor,
        )
        self.assertEqual(too_long_reason.status_code, 422)
        self.assertEqual(too_long_reason.json["error"], "invalid_request")
        self.assertIn("reason must be at most 2000", too_long_reason.json["detail"])
        with connect(self.db_path) as db:
            stored = db.execute("SELECT COUNT(*) FROM case_decisions").fetchone()[0]
        self.assertEqual(stored, 0)

        # The cap is inclusive, so a value exactly at the limit still succeeds.
        accepted = self.client.post(
            case_path,
            json={"disposition": "monitor", "reason": "x" * 2000},
            headers=self.advisor,
        )
        self.assertEqual(accepted.status_code, 201)

        thread_path = "/api/v1/assistant/threads"
        rejected_thread = self.client.post(
            thread_path, json={"title": "t" * 201}, headers=self.advisor
        )
        self.assertEqual(rejected_thread.status_code, 422)
        self.assertEqual(rejected_thread.json["error"], "invalid_request")
        self.assertIn("title must be at most 200", rejected_thread.json["detail"])
        created = self.client.post(thread_path, json={"title": "t" * 200}, headers=self.advisor)
        self.assertEqual(created.status_code, 201)
        thread_id = created.json["thread_id"]

        long_message = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            json={"content": "m" * 8001},
            headers=self.advisor,
        )
        self.assertEqual(long_message.status_code, 422)
        self.assertIn("content must be at most 8000", long_message.json["detail"])
        messages = self.client.get(
            f"/api/v1/assistant/threads/{thread_id}/messages", headers=self.advisor
        ).json
        self.assertEqual(messages["count"], 0)

    def test_max_body_bytes_configuration_is_validated(self):
        config = {"TESTING": True, "DB_PATH": str(self.db_path)}
        garbage = mock.patch.dict(os.environ, {"LEARNGUARD_MAX_BODY_BYTES": "1MiB"})
        with garbage, self.assertRaisesRegex(RuntimeError, "must be an integer"):
            create_app(config)
        too_small = mock.patch.dict(os.environ, {"LEARNGUARD_MAX_BODY_BYTES": "512"})
        with too_small, self.assertRaisesRegex(RuntimeError, "at least 1024"):
            create_app(config)
        with mock.patch.dict(os.environ, {"LEARNGUARD_MAX_BODY_BYTES": "2048"}):
            app = create_app(config)
        self.assertEqual(app.config["MAX_CONTENT_LENGTH"], 2048)


if __name__ == "__main__":
    unittest.main()
