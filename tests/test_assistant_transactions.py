"""BE-05: assistant turns persist in two short transactions around generation.

Phase A writes the user turn, its audit event and a reserved reply placeholder in one
transaction. Generation then runs with no transaction or row lock open. Phase B fills
the reservation and writes its audit event atomically. These tests use SQLite for
speed; PostgreSQL audit immutability is covered in ``test_audit_postgres``.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

# Ensure worktree's src is used even if an editable install exists in site-packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from provenance_fixtures import with_verified_provenance

from learnguard import api as api_module
from learnguard import db as db_module
from learnguard.api import create_app
from learnguard.contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    RiskFactor,
    RiskPrediction,
    SHAPMetadata,
    StudentKey,
)
from learnguard.db import (
    connect,
    insert_predictions,
    list_assistant_messages,
    set_oidc_subject_active,
)
from learnguard.oidc import Principal


class AssistantTransactionTests(unittest.TestCase):
    PRINCIPALS: ClassVar[dict[str, Principal]] = {"token-tx": Principal("advisor-tx", "advisor")}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = Path(self.temp.name) / "transactions.db"
        self.orig_provider = os.environ.get("LEARNGUARD_LLM_PROVIDER")
        os.environ["LEARNGUARD_LLM_PROVIDER"] = "none"
        self.addCleanup(
            lambda: (
                os.environ.__setitem__("LEARNGUARD_LLM_PROVIDER", self.orig_provider)
                if self.orig_provider is not None
                else os.environ.pop("LEARNGUARD_LLM_PROVIDER", None)
            )
        )
        self.app = create_app(
            {
                "TESTING": True,
                "AUTH_MODE": "oidc",
                "DB_PATH": str(self.db_path),
                "OIDC_ISSUER": "https://issuer.example",
                "OIDC_AUDIENCE": "learnguard-api",
                "OIDC_JWKS_URL": "https://issuer.example/keys",
            }
        )
        self.client = self.app.test_client()

        prediction = RiskPrediction(
            prediction_id="pred-tx-1",
            student_key=StudentKey("555101", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="notebook-lgb-transaction",
            feature_snapshot_id="snap-tx-1",
            risk_score=0.81,
            threshold=0.4004,
            predicted_label=1,
            risk_factors=[RiskFactor("vle_total_clicks", 6, 0.3, "ev-tx-1", ["snap-tx-1"])],
            limitations=["Day 27 only"],
            shap=SHAPMetadata("at_risk", "raw", 0.4, "top_k"),
        )
        prediction, snapshots = with_verified_provenance(prediction)
        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "advisor-tx", True)
            features = {feature: 0 for feature in FEATURES}
            features["vle_total_clicks"] = 6
            insert_predictions(
                db,
                [prediction],
                {
                    "model_version": "notebook-lgb-transaction",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-tx-1",
                "idem-tx-1",
                "req-tx-1",
                snapshots=snapshots,
            )

        self.verifier = patch(
            "learnguard.api.verify_access_token",
            side_effect=lambda token, **_kwargs: self.PRINCIPALS[token],
        )
        self.verifier.start()
        self.addCleanup(self.verifier.stop)

        def provider(system_prompt: str, user_prompt: str) -> str:
            return "Phản hồi kiểm thử transaction"

        provider.model = "test-llm"
        factory = patch("learnguard.api.configured_assistant_provider", return_value=provider)
        factory.start()
        self.addCleanup(factory.stop)

        self.headers = {"Authorization": "Bearer token-tx"}

    def _create_thread(self) -> str:
        response = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.headers,
            json={
                "student_id": "555101",
                "module_code": "AAA",
                "presentation_code": "2014J",
                "title": "Phiên transaction",
            },
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["thread_id"]

    def _ask(self, thread_id: str, content: str = "Vì sao sinh viên này có rủi ro?"):
        return self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={"content": content},
        )

    def _messages(self, thread_id: str) -> list[dict]:
        with connect(self.db_path) as db:
            return list_assistant_messages(db, thread_id)

    def _audit_actions(self) -> list[str]:
        with connect(self.db_path) as db:
            rows = db.execute("SELECT action FROM audit_events ORDER BY timestamp ASC").fetchall()
        return [row["action"] for row in rows]

    def test_audit_failure_in_phase_a_rolls_back_user_and_reserved_reply(self):
        thread_id = self._create_thread()
        with patch("learnguard.api.audit", side_effect=sqlite3.OperationalError("audit down")):
            response = self._ask(thread_id)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self._messages(thread_id), [])

    def test_audit_failure_in_phase_b_keeps_the_turn_without_a_partial_reply(self):
        thread_id = self._create_thread()

        def selective_audit(db, **kwargs):
            if kwargs.get("action") == "assistant_response":
                raise sqlite3.OperationalError("audit down")
            return db_module.audit(db, **kwargs)

        with patch("learnguard.api.audit", side_effect=selective_audit):
            response = self._ask(thread_id)

        self.assertEqual(response.status_code, 503)
        items = self._messages(thread_id)
        self.assertEqual([item["sender_role"] for item in items], ["user", "assistant"])
        self.assertEqual(items[1]["validation_status"], "pending")
        self.assertEqual(items[1]["content"], "")
        actions = self._audit_actions()
        self.assertIn("assistant_query", actions)
        self.assertNotIn("assistant_response", actions)

    def test_pending_reply_is_recovered_and_never_replayed_as_history(self):
        thread_id = self._create_thread()

        def selective_audit(db, **kwargs):
            if kwargs.get("action") == "assistant_response" and not failed:
                failed.append(True)
                raise sqlite3.OperationalError("audit down")
            return db_module.audit(db, **kwargs)

        failed: list[bool] = []
        with patch("learnguard.api.audit", side_effect=selective_audit):
            self.assertEqual(self._ask(thread_id, "Lượt hỏng").status_code, 503)
            self.assertEqual(self._ask(thread_id, "Lượt tiếp theo").status_code, 200)

        items = self._messages(thread_id)
        self.assertEqual(len(items), 4)
        self.assertEqual(items[1]["validation_status"], "pending")
        self.assertEqual(items[3]["generation_method"], "llm")
        self.assertIn("assistant_response", self._audit_actions())

    def test_unexpected_generation_error_still_persists_a_safe_reply(self):
        thread_id = self._create_thread()
        with patch(
            "learnguard.assistant_context.build_student_assistant_context",
            side_effect=RuntimeError("prompt engine exploded"),
        ):
            response = self._ask(thread_id)

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["validation_status"], "generation_failed")
        self.assertEqual(body["generation_method"], "rule_template")
        self.assertTrue(body["content"])
        self.assertEqual(body["citations"], [])
        self.assertEqual(len(self._messages(thread_id)), 2)

    def test_assistant_audit_rows_carry_full_metadata(self):
        thread_id = self._create_thread()
        self.assertEqual(self._ask(thread_id).status_code, 200)

        with connect(self.db_path) as db:
            rows = db.execute(
                "SELECT actor_id, actor_role, action, entity_type, entity_id, request_id, timestamp "
                "FROM audit_events WHERE action IN ('assistant_query','assistant_response')"
            ).fetchall()
        self.assertEqual({row["action"] for row in rows}, {"assistant_query", "assistant_response"})
        for row in rows:
            for key in (
                "actor_id",
                "actor_role",
                "entity_type",
                "entity_id",
                "request_id",
                "timestamp",
            ):
                self.assertTrue(row[key], f"{row['action']} missing {key}")

    def test_stream_reply_stays_pending_until_the_stream_completes(self):
        thread_id = self._create_thread()
        with patch("learnguard.api.configured_assistant_stream_provider", return_value=None):
            response = self.client.post(
                f"/api/v1/assistant/threads/{thread_id}/messages",
                headers={**self.headers, "Accept": "text/event-stream"},
                json={"content": "Câu hỏi stream"},
            )
            self.assertEqual(response.status_code, 200)

            iterator = iter(response.response)
            first = next(iterator)
            first_text = first if isinstance(first, str) else first.decode("utf-8")
            self.assertIn("event: metadata", first_text)
            # No transaction is held while streaming: the reserved row is still pending.
            items = self._messages(thread_id)
            self.assertEqual(items[1]["validation_status"], "pending")
            for chunk in iterator:
                if isinstance(chunk, bytes):
                    chunk.decode("utf-8")

        items = self._messages(thread_id)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[1]["content"], "Phản hồi kiểm thử transaction")
        self.assertEqual(items[1]["validation_status"], "passed")

    def test_message_insert_failure_in_phase_a_writes_nothing(self):
        thread_id = self._create_thread()

        with patch(
            "learnguard.api.insert_assistant_message",
            side_effect=sqlite3.OperationalError("insert down"),
        ):
            response = self._ask(thread_id)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self._messages(thread_id), [])
        self.assertNotIn("assistant_query", self._audit_actions())

    def test_missing_reply_placeholder_in_phase_b_keeps_no_partial_assistant_row(self):
        thread_id = self._create_thread()
        original = api_module.insert_assistant_message

        def insert_without_placeholder(db, **kwargs):
            if kwargs.get("sender_role") == "assistant":
                # Simulate a lost reservation: the row the phase B update expects is gone.
                return {
                    "message_id": kwargs["message_id"],
                    "thread_id": kwargs["thread_id"],
                    "sender_role": "assistant",
                    "content": "",
                    "citations": [],
                    "generation_method": None,
                    "provider_model": None,
                    "latency_ms": None,
                    "validation_status": "pending",
                    "created_at": db_module.utc_now(),
                }
            return original(db, **kwargs)

        with patch(
            "learnguard.api.insert_assistant_message", side_effect=insert_without_placeholder
        ):
            response = self._ask(thread_id)

        self.assertEqual(response.status_code, 503)
        items = self._messages(thread_id)
        self.assertEqual([item["sender_role"] for item in items], ["user"])
        actions = self._audit_actions()
        self.assertIn("assistant_query", actions)
        self.assertNotIn("assistant_response", actions)


class AdvisorWriteTransactionTests(unittest.TestCase):
    """Review and case-decision writes roll back with their audit event."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = Path(self.temp.name) / "advisor-writes.db"
        self.app = create_app(
            {
                "TESTING": True,
                "DB_PATH": str(self.db_path),
                "ADMIN_TOKEN": "admin-secret",
                "ADVISOR_TOKEN": "advisor-secret",
            }
        )
        self.client = self.app.test_client()
        self.headers = {"Authorization": "Bearer admin-secret"}

        prediction = RiskPrediction(
            prediction_id="pred-rv-1",
            student_key=StudentKey("555201", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="notebook-lgb-review",
            feature_snapshot_id="snap-rv-1",
            risk_score=0.66,
            threshold=0.4004,
            predicted_label=1,
            risk_factors=[RiskFactor("vle_total_clicks", 3, 0.1, "ev-rv-1", ["snap-rv-1"])],
            limitations=["Day 27 only"],
            shap=SHAPMetadata("at_risk", "raw", 0.4, "top_k"),
        )
        prediction, snapshots = with_verified_provenance(prediction)
        with connect(self.db_path) as db:
            features = {feature: 0 for feature in FEATURES}
            features["vle_total_clicks"] = 3
            insert_predictions(
                db,
                [prediction],
                {
                    "model_version": "notebook-lgb-review",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-rv-1",
                "idem-rv-1",
                "req-rv-1",
                snapshots=snapshots,
            )

        response = self.client.post(
            "/api/v1/risk-predictions/pred-rv-1/advisor-briefs", headers=self.headers
        )
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        self.brief_id = response.get_json()["brief_id"]

    def _scalar(self, sql: str, params: tuple = ()):
        with connect(self.db_path) as db:
            return db.execute(sql, params).fetchone()[0]

    def test_failed_audit_rolls_back_review_and_version_bump(self):
        with patch("learnguard.api.audit", side_effect=sqlite3.OperationalError("audit down")):
            response = self.client.post(
                f"/api/v1/advisor-briefs/{self.brief_id}/reviews",
                headers=self.headers,
                json={"base_version": 1, "decision": "approve", "reason": "Đồng ý"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM advisor_reviews WHERE brief_id=?", (self.brief_id,)),
            0,
        )
        self.assertEqual(
            self._scalar("SELECT version FROM advisor_briefs WHERE brief_id=?", (self.brief_id,)),
            1,
        )
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM audit_events WHERE action='brief.reviewed'"), 0
        )

    def test_successful_review_writes_complete_audit_metadata(self):
        response = self.client.post(
            f"/api/v1/advisor-briefs/{self.brief_id}/reviews",
            headers=self.headers,
            json={"base_version": 1, "decision": "approve", "reason": "Đồng ý"},
        )
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))

        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT actor_id, actor_role, action, entity_type, entity_id, request_id, timestamp "
                "FROM audit_events WHERE action='brief.reviewed'"
            ).fetchone()
        self.assertEqual(row["entity_id"], self.brief_id)
        for key in (
            "actor_id",
            "actor_role",
            "entity_type",
            "entity_id",
            "request_id",
            "timestamp",
        ):
            self.assertTrue(row[key], f"brief.reviewed missing {key}")

    def test_failed_audit_rolls_back_case_decision(self):
        with patch("learnguard.api.audit", side_effect=sqlite3.OperationalError("audit down")):
            response = self.client.post(
                "/api/v1/risk-predictions/pred-rv-1/case-decisions",
                headers=self.headers,
                json={
                    "disposition": "intervene",
                    "reason": "Cần hỗ trợ",
                    "action_owner": "advisor-rv",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM case_decisions WHERE prediction_id='pred-rv-1'"),
            0,
        )

    def test_audit_failure_rolls_back_every_review_decision(self):
        payloads = {
            "approve": {"decision": "approve", "reason": "Đồng ý"},
            "edit": {"decision": "edit", "reason": "Sửa câu chữ", "edited_text": "Bản đã sửa"},
            "reject": {"decision": "reject", "reason": "Không phù hợp"},
        }
        with patch("learnguard.api.audit", side_effect=sqlite3.OperationalError("audit down")):
            for name, extra in payloads.items():
                with self.subTest(decision=name):
                    response = self.client.post(
                        f"/api/v1/advisor-briefs/{self.brief_id}/reviews",
                        headers=self.headers,
                        json={"base_version": 1, **extra},
                    )
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(
                        self._scalar(
                            "SELECT COUNT(*) FROM advisor_reviews WHERE brief_id=?",
                            (self.brief_id,),
                        ),
                        0,
                    )
                    self.assertEqual(
                        self._scalar(
                            "SELECT version FROM advisor_briefs WHERE brief_id=?",
                            (self.brief_id,),
                        ),
                        1,
                    )

    def test_case_decision_writes_complete_audit_metadata(self):
        response = self.client.post(
            "/api/v1/risk-predictions/pred-rv-1/case-decisions",
            headers=self.headers,
            json={"disposition": "monitor", "reason": "Theo dõi thêm"},
        )
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))

        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT actor_id, actor_role, action, entity_type, entity_id, request_id, timestamp "
                "FROM audit_events WHERE action='case.decided'"
            ).fetchone()
        self.assertEqual(row["entity_id"], "pred-rv-1")
        for key in (
            "actor_id",
            "actor_role",
            "entity_type",
            "entity_id",
            "request_id",
            "timestamp",
        ):
            self.assertTrue(row[key], f"case.decided missing {key}")


if __name__ == "__main__":
    unittest.main()
