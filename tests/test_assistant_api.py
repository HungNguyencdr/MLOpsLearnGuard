from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import ClassVar
from unittest.mock import Mock, patch

# Ensure worktree's src is used even if an editable install exists in site-packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from provenance_fixtures import with_verified_provenance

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
    create_assistant_thread,
    get_assistant_thread,
    insert_assistant_feedback,
    insert_assistant_message,
    insert_predictions,
    list_assistant_messages,
    list_assistant_threads,
    set_oidc_subject_active,
)
from learnguard.oidc import Principal


class AssistantApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "test.db"
        self.app = create_app(
            {
                "TESTING": True,
                "DB_PATH": str(self.db_path),
                "ADMIN_TOKEN": "admin-secret",
                "ADVISOR_TOKEN": "advisor-secret",
            }
        )
        self.client = self.app.test_client()
        self.advisor_headers = {"Authorization": "Bearer advisor-secret"}
        self.admin_headers = {"Authorization": "Bearer admin-secret"}

        # Seed sample risk prediction for student 2065691
        prediction = RiskPrediction(
            prediction_id="pred-2065691",
            student_key=StudentKey("2065691", "AAA", "2013J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="lightgbm-v1.2",
            feature_snapshot_id="snap-2065691",
            risk_score=0.932,
            threshold=0.4004,
            predicted_label=1,
            risk_factors=[
                RiskFactor("vle_click_homepage", 4.0, 0.312, "ev-vle-homepage-01"),
                RiskFactor("assess_cma_avg_score", 42.5, 0.285, "ev-assess-avg-02"),
            ],
            limitations=["Day 27 only"],
            shap=SHAPMetadata("at_risk", "raw", 0.4, "top_k"),
        )
        prediction, snapshots = with_verified_provenance(prediction)
        with connect(self.db_path) as db:
            features = {feature: 0 for feature in FEATURES}
            features["vle_click_homepage"] = 4.0
            features["assess_avg_score"] = 42.5
            insert_predictions(
                db,
                [prediction],
                {
                    "model_version": "lightgbm-v1.2",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-assistant-1",
                "idemp-key-1",
                "req-seed-1",
                snapshots=snapshots,
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_unauthenticated_assistant_endpoints(self):
        """Endpoints return 401 Unauthorized when missing authentication token."""
        endpoints = [
            ("POST", "/api/v1/assistant/threads", {"title": "Test"}),
            ("GET", "/api/v1/assistant/threads", None),
            ("GET", "/api/v1/assistant/threads/th-mock/messages", None),
            ("POST", "/api/v1/assistant/threads/th-mock/messages", {"content": "Hello"}),
            ("POST", "/api/v1/assistant/messages/msg-mock/feedback", {"rating": "THUMBS_UP"}),
        ]
        for method, path, data in endpoints:
            if method == "POST":
                res = self.client.post(path, json=data or {})
            else:
                res = self.client.get(path)
            self.assertEqual(res.status_code, 401, f"Expected 401 for {method} {path}")
            self.assertEqual(res.get_json()["error"], "authentication_required")

    def test_create_and_list_threads(self):
        """Create new assistant thread and retrieve list of threads for advisor."""
        res = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.advisor_headers,
            json={
                "student_id": "2065691",
                "module_code": "AAA",
                "presentation_code": "2013J",
                "title": "Tra cứu rủi ro SV 2065691",
            },
        )
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertIn("thread_id", data)
        self.assertTrue(data["thread_id"].startswith("th-"))
        self.assertEqual(data["title"], "Tra cứu rủi ro SV 2065691")
        self.assertIn("created_at", data)
        thread_id = data["thread_id"]

        # List threads
        list_res = self.client.get("/api/v1/assistant/threads", headers=self.advisor_headers)
        self.assertEqual(list_res.status_code, 200)
        list_data = list_res.get_json()
        self.assertEqual(list_data["count"], 1)
        self.assertEqual(len(list_data["items"]), 1)
        item = list_data["items"][0]
        self.assertEqual(item["thread_id"], thread_id)
        self.assertEqual(item["student_id"], "2065691")
        self.assertEqual(item["message_count"], 0)

    def test_post_message_json(self):
        """Post a message and receive standard non-streaming JSON response."""
        thread_res = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.advisor_headers,
            json={"student_id": "2065691", "title": "Chat SV 2065691"},
        )
        thread_id = thread_res.get_json()["thread_id"]

        with patch("learnguard.api.configured_assistant_provider", return_value=None):
            msg_res = self.client.post(
                f"/api/v1/assistant/threads/{thread_id}/messages",
                headers=self.advisor_headers,
                json={"content": "Tại sao sinh viên có rủi ro cao?"},
            )
        self.assertEqual(msg_res.status_code, 200)
        msg_data = msg_res.get_json()
        self.assertEqual(msg_data["thread_id"], thread_id)
        self.assertEqual(msg_data["sender_role"], "assistant")
        self.assertIn("2065691", msg_data["content"])
        self.assertIn("citations", msg_data)
        self.assertIn("ev-vle-homepage-01", msg_data["citations"])
        self.assertIn("message_id", msg_data)

        # Verify message history contains both user and assistant messages
        history_res = self.client.get(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.advisor_headers,
        )
        self.assertEqual(history_res.status_code, 200)
        history = history_res.get_json()
        self.assertEqual(history["count"], 2)
        self.assertEqual(history["items"][0]["sender_role"], "user")
        self.assertEqual(history["items"][0]["content"], "Tại sao sinh viên có rủi ro cao?")
        self.assertEqual(history["items"][1]["sender_role"], "assistant")

    @patch.dict(
        os.environ,
        {
            "LEARNGUARD_LLM_PROVIDER": "gemini",
            "LEARNGUARD_GEMINI_API_KEY": "unit-test-key",
            "LEARNGUARD_GEMINI_MODEL": "unit-test-gemini",
            "LEARNGUARD_LLM_PROVIDER_APPROVED": "true",
            "LEARNGUARD_LLM_DATA_SHARING_APPROVED": "true",
            "LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION": "local-provisional-v1",
        },
        clear=True,
    )
    @patch("learnguard.advisor.requests.post")
    def test_chat_api_calls_gemini_and_persists_generation_metadata(self, post: Mock):
        """A chat request with a prediction calls Gemini and persists its validated result."""
        answer = (
            "Tương tác trang chủ ghi nhận 4 lượt "
            "[evidence:ev-vle-homepage-01]. Từ tuần 5 trở đi, cố vấn có thể liên hệ trao đổi để xác minh thêm."
        )
        response = Mock()
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": answer}]}}]}
        post.return_value = response

        thread_res = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.advisor_headers,
            json={
                "student_id": "2065691",
                "module_code": "AAA",
                "presentation_code": "2013J",
            },
        )
        self.assertEqual(thread_res.status_code, 201)
        thread_id = thread_res.get_json()["thread_id"]

        result = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.advisor_headers,
            json={"content": "Vì sao rủi ro cao?"},
        )

        self.assertEqual(result.status_code, 200)
        message = result.get_json()
        expected_content = "Tương tác trang chủ ghi nhận 4 lượt. Từ tuần 5 trở đi, cố vấn có thể liên hệ trao đổi để xác minh thêm."
        self.assertEqual(message["content"], expected_content)
        self.assertEqual(message["generation_method"], "llm")
        self.assertEqual(message["provider_model"], "unit-test-gemini")
        self.assertEqual(message["validation_status"], "passed")
        self.assertEqual(message["citations"], ["ev-vle-homepage-01"])
        post.assert_called_once()

        request = post.call_args.kwargs
        prompt_text = request["json"]["contents"][0]["parts"][0]["text"]
        self.assertIn("Vì sao rủi ro cao?", prompt_text)
        self.assertIn("[evidence:REF1]", prompt_text)
        self.assertNotIn("ev-vle-homepage-01", prompt_text)

        history = self.client.get(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.advisor_headers,
        ).get_json()
        saved = history["items"][-1]
        self.assertEqual(saved["generation_method"], "llm")
        self.assertEqual(saved["provider_model"], "unit-test-gemini")
        self.assertEqual(saved["validation_status"], "passed")

    def test_post_message_sse_streaming(self):
        """Post a message with Accept: text/event-stream and verify SSE events stream."""
        thread_res = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.advisor_headers,
            json={"student_id": "2065691", "title": "SSE Chat"},
        )
        thread_id = thread_res.get_json()["thread_id"]

        sse_headers = dict(self.advisor_headers)
        sse_headers["Accept"] = "text/event-stream"

        with patch("learnguard.api.configured_assistant_stream_provider", return_value=None):
            res = self.client.post(
                f"/api/v1/assistant/threads/{thread_id}/messages",
                headers=sse_headers,
                json={"content": "Tóm tắt tình hình tương tác VLE?", "stream": True},
            )
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/event-stream", res.content_type)

        stream_text = res.get_data(as_text=True)
        self.assertIn("event: metadata", stream_text)
        self.assertIn("event: token", stream_text)
        self.assertIn("event: citations", stream_text)
        self.assertIn("event: done", stream_text)

        # Parse events to ensure valid JSON payloads
        events = {}
        for block in stream_text.strip().split("\n\n"):
            lines = block.strip().split("\n")
            if len(lines) >= 2 and lines[0].startswith("event:") and lines[1].startswith("data:"):
                ev_name = lines[0].removeprefix("event:").strip()
                ev_data = json.loads(lines[1].removeprefix("data:").strip())
                events[ev_name] = ev_data

        self.assertIn("metadata", events)
        self.assertIn("message_id", events["metadata"])
        self.assertNotIn("model", events["metadata"])
        self.assertIn("citations", events)
        self.assertIsInstance(events["citations"]["citations"], list)
        self.assertIn("done", events)
        self.assertEqual(events["done"]["status"], "completed")

        # Verify assistant message was saved to database
        history_res = self.client.get(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.advisor_headers,
        )
        self.assertEqual(history_res.status_code, 200)
        self.assertEqual(history_res.get_json()["count"], 2)

    def test_post_feedback(self):
        """Submit feedback on assistant response and verify database persistence."""
        thread_res = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.advisor_headers,
            json={"title": "Feedback test"},
        )
        thread_id = thread_res.get_json()["thread_id"]

        msg_res = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.advisor_headers,
            json={"content": "Đưa ra lời khuyên"},
        )
        msg_id = msg_res.get_json()["message_id"]

        # Submit positive feedback
        fb_res = self.client.post(
            f"/api/v1/assistant/messages/{msg_id}/feedback",
            headers=self.advisor_headers,
            json={
                "rating": "THUMBS_UP",
                "category": "HELPFUL",
                "comment": "Bằng chứng rất rõ ràng.",
            },
        )
        self.assertEqual(fb_res.status_code, 200)
        fb_data = fb_res.get_json()
        self.assertEqual(fb_data["status"], "recorded")
        self.assertIn("feedback_id", fb_data)

        # Check DB
        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT * FROM assistant_feedback WHERE feedback_id = ?",
                (fb_data["feedback_id"],),
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["rating"], "THUMBS_UP")
            self.assertEqual(row["category"], "HELPFUL")
            self.assertEqual(row["comment"], "Bằng chứng rất rõ ràng.")

        # Test invalid rating
        bad_fb = self.client.post(
            f"/api/v1/assistant/messages/{msg_id}/feedback",
            headers=self.advisor_headers,
            json={"rating": "INVALID"},
        )
        self.assertEqual(bad_fb.status_code, 422)

    def test_audit_event_logged_on_query(self):
        """Verify audit_events table logs assistant threads, queries, responses, and feedback."""
        # 1. Create thread
        t_res = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.advisor_headers,
            json={"title": "Audit log thread"},
        )
        t_id = t_res.get_json()["thread_id"]

        # 2. Query assistant
        m_res = self.client.post(
            f"/api/v1/assistant/threads/{t_id}/messages",
            headers=self.advisor_headers,
            json={"content": "Kiểm tra audit log"},
        )
        m_id = m_res.get_json()["message_id"]

        # 3. Submit feedback
        self.client.post(
            f"/api/v1/assistant/messages/{m_id}/feedback",
            headers=self.advisor_headers,
            json={"rating": "THUMBS_DOWN", "comment": "Cần thêm chi tiết"},
        )

        with connect(self.db_path) as db:
            rows = db.execute(
                "SELECT action, entity_type, prompt_version FROM audit_events"
            ).fetchall()
            actions = [r["action"] for r in rows]
            self.assertIn("assistant_thread.created", actions)
            self.assertIn("assistant_query", actions)
            self.assertIn("assistant_response", actions)
            self.assertIn("assistant_feedback", actions)
            response_events = [r for r in rows if r["action"] == "assistant_response"]
            self.assertEqual(len(response_events), 1)
            self.assertEqual(response_events[0]["prompt_version"], "assistant-chat-v3")

    def test_db_dao_crud_and_cascade(self):
        """Verify direct db.py DAO functions and cascade deletion."""
        # Create thread
        t = create_assistant_thread(
            self.db_path,
            thread_id="th-dao-1",
            actor_id="adv-1",
            title="DAO Thread",
            student_id="s-100",
        )
        self.assertEqual(t["thread_id"], "th-dao-1")

        retrieved = get_assistant_thread(self.db_path, "th-dao-1")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved["title"], "DAO Thread")

        threads = list_assistant_threads(self.db_path, actor_id="adv-1")
        self.assertEqual(len(threads), 1)

        # Insert message
        m = insert_assistant_message(
            self.db_path,
            message_id="msg-dao-1",
            thread_id="th-dao-1",
            sender_role="user",
            content="Hello DAO",
            citations=["ev-1"],
        )
        self.assertEqual(m["message_id"], "msg-dao-1")

        msgs = list_assistant_messages(self.db_path, "th-dao-1")
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["content"], "Hello DAO")
        self.assertEqual(msgs[0]["citations"], ["ev-1"])

        # Insert feedback
        fb = insert_assistant_feedback(
            self.db_path,
            feedback_id="fb-dao-1",
            message_id="msg-dao-1",
            actor_id="adv-1",
            rating="THUMBS_UP",
        )
        self.assertEqual(fb["feedback_id"], "fb-dao-1")

        # Cascade delete test
        with connect(self.db_path) as db:
            db.execute("DELETE FROM assistant_threads WHERE thread_id = 'th-dao-1'")

        self.assertIsNone(get_assistant_thread(self.db_path, "th-dao-1"))
        self.assertEqual(len(list_assistant_messages(self.db_path, "th-dao-1")), 0)
        with connect(self.db_path) as db:
            fb_count = db.execute(
                "SELECT COUNT(*) FROM assistant_feedback WHERE feedback_id = 'fb-dao-1'"
            ).fetchone()[0]
            self.assertEqual(fb_count, 0)


class AssistantThreadAuthorizationTests(unittest.TestCase):
    """BE-01: assistant threads, messages and feedback are owner-scoped resources."""

    PRINCIPALS: ClassVar[dict[str, Principal]] = {
        "token-advisor-a": Principal("advisor-a", "advisor"),
        "token-advisor-b": Principal("advisor-b", "advisor"),
        "token-admin": Principal("admin-1", "admin"),
    }

    def setUp(self):
        self.orig_provider = os.environ.get("LEARNGUARD_LLM_PROVIDER")
        os.environ["LEARNGUARD_LLM_PROVIDER"] = "none"
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "idor.db"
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
        with connect(self.db_path) as db:
            for subject in ("advisor-a", "advisor-b", "admin-1"):
                set_oidc_subject_active(db, subject, True)
        # Distinct verified OIDC principals; tokens map to subjects like an IdP would.
        self.verifier = patch(
            "learnguard.api.verify_access_token",
            side_effect=lambda token, **_kwargs: self.PRINCIPALS[token],
        )
        self.verifier.start()
        self.addCleanup(self.verifier.stop)
        self.headers_a = {"Authorization": "Bearer token-advisor-a"}
        self.headers_b = {"Authorization": "Bearer token-advisor-b"}
        self.headers_admin = {"Authorization": "Bearer token-admin"}

    def tearDown(self):
        if self.orig_provider is not None:
            os.environ["LEARNGUARD_LLM_PROVIDER"] = self.orig_provider
        else:
            os.environ.pop("LEARNGUARD_LLM_PROVIDER", None)
        self.temp.cleanup()

    def _messages_path(self, thread_id: str) -> str:
        return f"/api/v1/assistant/threads/{thread_id}/messages"

    def _feedback_path(self, message_id: str) -> str:
        return f"/api/v1/assistant/messages/{message_id}/feedback"

    def _create_thread(self, headers=None, title: str = "Thread A") -> str:
        response = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.headers_a if headers is None else headers,
            json={"title": title},
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["thread_id"]

    def _post_message(self, thread_id: str, headers=None, content: str = "Vì sao rủi ro cao?"):
        return self.client.post(
            self._messages_path(thread_id),
            headers=self.headers_a if headers is None else headers,
            json={"content": content},
        )

    def _owner_with_message(self) -> tuple[str, str]:
        thread_id = self._create_thread()
        response = self._post_message(thread_id)
        self.assertEqual(response.status_code, 200)
        return thread_id, response.get_json()["message_id"]

    def _scalar(self, sql: str, params: tuple = ()):
        with connect(self.db_path) as db:
            return db.execute(sql, params).fetchone()[0]

    def test_owner_get_returns_history_and_keeps_contract(self):
        thread_id = self._create_thread()
        message = self._post_message(thread_id).get_json()

        response = self.client.get(self._messages_path(thread_id), headers=self.headers_a)

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["thread_id"], thread_id)
        self.assertEqual(body["count"], 2)
        self.assertEqual(body["items"][0]["sender_role"], "user")
        self.assertEqual(body["items"][1]["message_id"], message["message_id"])

    def test_chat_without_selected_student_never_calls_provider(self):
        thread_id = self._create_thread()
        provider = Mock(return_value="Sinh viên có dữ liệu rủi ro.")
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self._post_message(thread_id)

        self.assertEqual(response.status_code, 200)
        provider.assert_not_called()
        message = response.get_json()
        self.assertEqual(message["generation_method"], "rule_template")
        self.assertNotEqual(message["validation_status"], "passed")

    def test_non_owner_get_is_forbidden(self):
        thread_id, _ = self._owner_with_message()

        response = self.client.get(self._messages_path(thread_id), headers=self.headers_b)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"], "forbidden")

    def test_admin_get_reads_any_thread(self):
        thread_id, _ = self._owner_with_message()

        response = self.client.get(self._messages_path(thread_id), headers=self.headers_admin)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["count"], 2)

    def test_anonymous_get_is_unauthenticated(self):
        thread_id, _ = self._owner_with_message()

        response = self.client.get(self._messages_path(thread_id))

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["error"], "authentication_required")

    def test_owner_post_persists_both_turns(self):
        thread_id = self._create_thread()

        response = self._post_message(thread_id)

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["sender_role"], "assistant")
        self.assertEqual(body["thread_id"], thread_id)
        count = self._scalar(
            "SELECT COUNT(*) FROM assistant_messages WHERE thread_id = ?", (thread_id,)
        )
        self.assertEqual(count, 2)

    def test_non_owner_post_is_forbidden_without_side_effects(self):
        thread_id, _ = self._owner_with_message()
        before_messages = self._scalar(
            "SELECT COUNT(*) FROM assistant_messages WHERE thread_id = ?", (thread_id,)
        )
        before_queries = self._scalar(
            "SELECT COUNT(*) FROM audit_events WHERE action = 'assistant_query'"
        )
        before_updated = self._scalar(
            "SELECT updated_at FROM assistant_threads WHERE thread_id = ?", (thread_id,)
        )

        response = self._post_message(thread_id, headers=self.headers_b)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"], "forbidden")
        self.assertEqual(
            self._scalar(
                "SELECT COUNT(*) FROM assistant_messages WHERE thread_id = ?", (thread_id,)
            ),
            before_messages,
        )
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM audit_events WHERE action = 'assistant_query'"),
            before_queries,
        )
        self.assertEqual(
            self._scalar(
                "SELECT updated_at FROM assistant_threads WHERE thread_id = ?", (thread_id,)
            ),
            before_updated,
        )
        self.assertEqual(
            self._scalar(
                "SELECT actor_id FROM assistant_threads WHERE thread_id = ?", (thread_id,)
            ),
            "advisor-a",
        )

    def test_admin_post_is_allowed_on_any_thread(self):
        thread_id, _ = self._owner_with_message()

        response = self._post_message(thread_id, headers=self.headers_admin)

        self.assertEqual(response.status_code, 200)

    def test_non_owner_feedback_is_forbidden_without_side_effects(self):
        _, message_id = self._owner_with_message()
        before_feedback = self._scalar("SELECT COUNT(*) FROM assistant_feedback")

        response = self.client.post(
            self._feedback_path(message_id),
            headers=self.headers_b,
            json={"rating": "THUMBS_UP"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"], "forbidden")
        self.assertEqual(self._scalar("SELECT COUNT(*) FROM assistant_feedback"), before_feedback)
        self.assertEqual(
            self._scalar("SELECT COUNT(*) FROM audit_events WHERE action = 'assistant_feedback'"), 0
        )

    def test_owner_feedback_is_recorded(self):
        _, message_id = self._owner_with_message()

        response = self.client.post(
            self._feedback_path(message_id),
            headers=self.headers_a,
            json={"rating": "THUMBS_UP"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "recorded")

    def test_admin_feedback_is_allowed(self):
        _, message_id = self._owner_with_message()

        response = self.client.post(
            self._feedback_path(message_id),
            headers=self.headers_admin,
            json={"rating": "THUMBS_DOWN"},
        )

        self.assertEqual(response.status_code, 200)

    def test_unknown_resources_return_not_found(self):
        owner_unknown = self.client.get(
            self._messages_path("th-does-not-exist"), headers=self.headers_a
        )
        self.assertEqual(owner_unknown.status_code, 404)
        self.assertEqual(owner_unknown.get_json()["error"], "not_found")

        # A non-owner must not learn whether an unknown thread exists.
        non_owner_unknown = self.client.get(
            self._messages_path("th-does-not-exist"), headers=self.headers_b
        )
        self.assertEqual(non_owner_unknown.status_code, 404)

        missing_message = self.client.post(
            self._feedback_path("msg-does-not-exist"),
            headers=self.headers_a,
            json={"rating": "THUMBS_UP"},
        )
        self.assertEqual(missing_message.status_code, 404)


class AssistantPredictionIdentityTests(unittest.TestCase):
    """BE-02: assistant context comes only from the exact requested student record."""

    PRINCIPALS: ClassVar[dict[str, Principal]] = {
        "token-advisor": Principal("advisor-identity", "advisor"),
    }
    # (student, module, presentation, score, evidence_id, feature, formatted_score)
    IDENTITIES = (
        ("777001", "AAA", "2014J", 0.93, "ev-aaa-2014j", "vle_total_clicks", "93.0%"),
        ("777001", "BBB", "2014J", 0.41, "ev-bbb-2014j", "vle_click_homepage", "41.0%"),
        ("777001", "AAA", "2013J", 0.62, "ev-aaa-2013j", "assess_cma_avg_score", "62.0%"),
        ("777002", "AAA", "2014J", 0.99, "ev-student-b", "vle_active_days", "99.0%"),
    )

    def setUp(self):
        self.orig_provider = os.environ.get("LEARNGUARD_LLM_PROVIDER")
        os.environ["LEARNGUARD_LLM_PROVIDER"] = "none"
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "identity.db"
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
        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "advisor-identity", True)
        self.verifier = patch(
            "learnguard.api.verify_access_token",
            side_effect=lambda token, **_kwargs: self.PRINCIPALS[token],
        )
        self.verifier.start()
        self.addCleanup(self.verifier.stop)
        self.headers = {"Authorization": "Bearer token-advisor"}

        predictions = [
            RiskPrediction(
                prediction_id=f"pred-identity-{index}",
                student_key=StudentKey(student, module, presentation),
                cutoff_day=CUTOFF_DAY,
                status="READY",
                model_version="notebook-lgb-identity",
                feature_snapshot_id=f"snap-identity-{index}",
                risk_score=score,
                threshold=0.4004,
                predicted_label=int(score >= 0.4004),
                risk_factors=[RiskFactor(feature, 4.0, 0.2, evidence, [f"snap-identity-{index}"])],
                limitations=["Day 27 only"],
                shap=SHAPMetadata("at_risk", "raw", 0.4, "top_k"),
            )
            for index, (
                student,
                module,
                presentation,
                score,
                evidence,
                feature,
                _,
            ) in enumerate(self.IDENTITIES)
        ]
        predictions.append(
            RiskPrediction(
                prediction_id="pred-identity-insufficient",
                student_key=StudentKey("777003", "AAA", "2014J"),
                cutoff_day=CUTOFF_DAY,
                status="INSUFFICIENT_DATA",
                model_version="notebook-lgb-identity",
                feature_snapshot_id="snap-identity-insufficient",
            )
        )
        predictions, snapshots = with_verified_provenance(predictions)
        with connect(self.db_path) as db:
            identity_snapshots = {}
            for index, (_, _, _, _, _, feature, _) in enumerate(self.IDENTITIES):
                snapshot_features = {feature_name: 0 for feature_name in FEATURES}
                snapshot_features[feature] = 4.0
                identity_snapshots[f"snap-identity-{index}"] = snapshot_features
            insert_predictions(
                db,
                predictions,
                {
                    "model_version": "notebook-lgb-identity",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-identity-1",
                "idempotency-identity-1",
                "request-identity-1",
                snapshots=snapshots,
            )

    def tearDown(self):
        if self.orig_provider is not None:
            os.environ["LEARNGUARD_LLM_PROVIDER"] = self.orig_provider
        else:
            os.environ.pop("LEARNGUARD_LLM_PROVIDER", None)
        self.temp.cleanup()

    def _create_thread(self, student_id, module, presentation):
        response = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.headers,
            json={
                "student_id": student_id,
                "module_code": module,
                "presentation_code": presentation,
                "title": f"Tra cứu rủi ro SV {student_id}",
            },
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["thread_id"]

    def _ask(self, thread_id, content="Vì sao sinh viên có rủi ro cao?"):
        response = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={"content": content},
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def _no_prediction_message(self, student_id):
        return (
            f"Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên {student_id} tại mốc Ngày 27.\n\n"
            "Cố vấn nên liên hệ trực tiếp với sinh viên để nắm bắt tình hình học tập thực tế."
        )

    def _assert_no_foreign_context(self, message, allowed_evidence):
        body = f"{message['content']} {message['citations']}"
        for _, _, _, _, evidence, _, percent in self.IDENTITIES:
            if evidence == allowed_evidence:
                continue
            self.assertNotIn(evidence, body)
            self.assertNotIn(percent, message["content"])

    def test_prediction_matches_student_module_and_presentation(self):
        for student, module, presentation, _, evidence, _, percent in self.IDENTITIES:
            with self.subTest(student=student, module=module, presentation=presentation):
                thread_id = self._create_thread(student, module, presentation)
                message = self._ask(thread_id)
                self.assertIn(student, message["content"])
                self.assertIn(percent, message["content"])
                self.assertEqual(message["citations"], [evidence])
                self._assert_no_foreign_context(message, evidence)

    def test_student_without_prediction_gets_no_data_message(self):
        thread_id = self._create_thread("777999", "AAA", "2014J")

        message = self._ask(thread_id)

        self.assertEqual(message["content"], self._no_prediction_message("777999"))
        self.assertEqual(message["citations"], [])
        self.assertNotIn("%", message["content"])
        for _, _, _, _, evidence, _, _ in self.IDENTITIES:
            self.assertNotIn(evidence, message["content"])

    def test_unknown_student_never_receives_another_students_prediction(self):
        thread_id = self._create_thread("888888", "AAA", "2014J")

        message = self._ask(thread_id)

        self.assertEqual(message["content"], self._no_prediction_message("888888"))
        self.assertEqual(message["citations"], [])
        self.assertNotIn("%", message["content"])
        self._assert_no_foreign_context(message, None)

    def test_matching_module_and_presentation_are_required(self):
        for module, presentation in (("CCC", "2014J"), ("AAA", "2015J"), ("CCC", "2015J")):
            with self.subTest(module=module, presentation=presentation):
                thread_id = self._create_thread("777001", module, presentation)
                message = self._ask(thread_id)
                self.assertEqual(message["content"], self._no_prediction_message("777001"))
                self.assertEqual(message["citations"], [])
                for _, _, _, _, evidence, _, percent in self.IDENTITIES:
                    self.assertNotIn(evidence, message["content"])
                    self.assertNotIn(percent, message["content"])

    def test_multiple_students_keep_their_own_prediction(self):
        thread_a = self._create_thread("777001", "AAA", "2014J")
        thread_b = self._create_thread("777002", "AAA", "2014J")

        message_a = self._ask(thread_a)
        message_b = self._ask(thread_b)

        self.assertEqual(message_a["citations"], ["ev-aaa-2014j"])
        self.assertEqual(message_b["citations"], ["ev-student-b"])
        self.assertNotIn("99.0%", message_a["content"])
        self.assertNotIn("93.0%", message_b["content"])

    def test_non_ready_prediction_is_not_used_as_context(self):
        thread_id = self._create_thread("777003", "AAA", "2014J")

        message = self._ask(thread_id)

        self.assertEqual(message["content"], self._no_prediction_message("777003"))
        self.assertEqual(message["citations"], [])

    def test_missing_prediction_never_calls_the_llm_without_context(self):
        thread_id = self._create_thread("888888", "AAA", "2014J")
        responder = Mock(return_value="Nội dung không có căn cứ")

        with patch("learnguard.api.configured_assistant_provider", return_value=responder):
            message = self._ask(thread_id)

        responder.assert_not_called()
        self.assertEqual(message["content"], self._no_prediction_message("888888"))

    def test_invalid_snapshot_is_rejected_before_provider_brief_or_audit(self):
        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT features_json FROM feature_snapshots WHERE snapshot_id='snap-identity-0'"
            ).fetchone()
            features = json.loads(row[0])
            features.pop("vle_click_homepage")
            db.execute(
                "UPDATE feature_snapshots SET features_json=? WHERE snapshot_id='snap-identity-0'",
                (json.dumps(features),),
            )

        brief_provider = Mock()
        chat_provider = Mock(return_value="should never be called")
        thread_id = self._create_thread("777001", "AAA", "2014J")
        with (
            patch("learnguard.api.configured_provider", return_value=brief_provider),
            patch("learnguard.api.configured_assistant_provider", return_value=chat_provider),
        ):
            brief_response = self.client.post(
                "/api/v1/risk-predictions/pred-identity-0/advisor-briefs",
                headers=self.headers,
            )
            message = self._ask(thread_id)

        self.assertEqual(brief_response.status_code, 422)
        brief_provider.assert_not_called()
        chat_provider.assert_not_called()
        self.assertEqual(message["validation_status"], "no_prediction")
        with connect(self.db_path) as db:
            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM advisor_briefs WHERE prediction_id='pred-identity-0'"
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM audit_events "
                    "WHERE entity_type='advisor_brief' AND action='brief.created'"
                ).fetchone()[0],
                0,
            )

    def test_requested_prediction_id_mismatch_never_uses_another_prediction(self):
        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT payload_json FROM risk_predictions WHERE prediction_id='pred-identity-0'"
            ).fetchone()
            payload = json.loads(row[0])
            payload["prediction_id"] = "pred-someone-else"
            db.execute(
                "UPDATE risk_predictions SET payload_json=? WHERE prediction_id='pred-identity-0'",
                (json.dumps(payload),),
            )

        provider = Mock()
        with patch("learnguard.api.configured_provider", return_value=provider):
            response = self.client.post(
                "/api/v1/risk-predictions/pred-identity-0/advisor-briefs",
                headers=self.headers,
            )

        self.assertEqual(response.status_code, 422)
        provider.assert_not_called()
        self.assertEqual(
            self._scalar(
                "SELECT COUNT(*) FROM advisor_briefs WHERE prediction_id='pred-identity-0'"
            ),
            0,
        )

    def _scalar(self, sql):
        with connect(self.db_path) as db:
            return db.execute(sql).fetchone()[0]

    def test_stored_prediction_identity_is_not_rewritten(self):
        self._ask(self._create_thread("888889", "AAA", "2014J"))
        self._ask(self._create_thread("777001", "AAA", "2014J"))

        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT payload_json FROM risk_predictions WHERE prediction_id = 'pred-identity-0'"
            ).fetchone()

        payload = json.loads(row[0])
        self.assertEqual(payload["student_key"]["id_student"], "777001")
        self.assertEqual(payload["student_key"]["code_module"], "AAA")
        self.assertEqual(payload["student_key"]["code_presentation"], "2014J")

    def test_thread_identity_is_kept_for_later_turns(self):
        response = self.client.post(
            "/api/v1/assistant/threads", headers=self.headers, json={"title": "Phiên trống"}
        )
        thread_id = response.get_json()["thread_id"]

        first = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={
                "content": "Tình hình học tập thế nào?",
                "context": {
                    "student_id": "777001",
                    "module_code": "AAA",
                    "presentation_code": "2014J",
                },
            },
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.get_json()["citations"], ["ev-aaa-2014j"])

        second = self._ask(thread_id, content="Cần hỗ trợ gì tiếp theo?")

        self.assertEqual(second["citations"], ["ev-aaa-2014j"])
        self.assertIn("93.0%", second["content"])


class AssistantMultiTurnTests(unittest.TestCase):
    """BE-04: history is scoped to one thread, ordered, capped and sent to orchestration."""

    PRINCIPALS: ClassVar[dict[str, Principal]] = {
        "token-advisor": Principal("advisor-mt", "advisor"),
    }

    def setUp(self):
        self.orig_provider = os.environ.get("LEARNGUARD_LLM_PROVIDER")
        os.environ["LEARNGUARD_LLM_PROVIDER"] = "none"
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "multiturn.db"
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
        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "advisor-mt", True)
        self.verifier = patch(
            "learnguard.api.verify_access_token",
            side_effect=lambda token, **_kwargs: self.PRINCIPALS[token],
        )
        self.verifier.start()
        self.addCleanup(self.verifier.stop)
        self.headers = {"Authorization": "Bearer token-advisor"}

        prediction = RiskPrediction(
            prediction_id="pred-mt-1",
            student_key=StudentKey("555001", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="notebook-lgb-multiturn",
            feature_snapshot_id="snap-mt-1",
            risk_score=0.77,
            threshold=0.4004,
            predicted_label=1,
            risk_factors=[RiskFactor("vle_total_clicks", 5, 0.2, "ev-mt-1", ["snap-mt-1"])],
            limitations=["Day 27 only"],
            shap=SHAPMetadata("at_risk", "raw", 0.4, "top_k"),
        )
        prediction, snapshots = with_verified_provenance(prediction)
        with connect(self.db_path) as db:
            features = {feature: 0 for feature in FEATURES}
            features["vle_total_clicks"] = 5
            insert_predictions(
                db,
                [prediction],
                {
                    "model_version": "notebook-lgb-multiturn",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-mt-1",
                "idem-mt-1",
                "req-mt-1",
                snapshots=snapshots,
            )

        self.prompts: list[tuple[str, str]] = []

        def provider(system_prompt: str, user_prompt: str) -> str:
            self.prompts.append((system_prompt, user_prompt))
            return "Trả lời LLM [evidence:ev-mt-1]"

        provider.model = "test-llm"
        self.provider = provider
        factory = patch("learnguard.api.configured_assistant_provider", return_value=provider)
        factory.start()
        self.addCleanup(factory.stop)

    def tearDown(self):
        if self.orig_provider is not None:
            os.environ["LEARNGUARD_LLM_PROVIDER"] = self.orig_provider
        else:
            os.environ.pop("LEARNGUARD_LLM_PROVIDER", None)
        self.temp.cleanup()

    def _create_thread(
        self,
        student_id: str = "555001",
        module: str = "AAA",
        presentation: str = "2014J",
        title: str = "Phiên multi-turn",
    ) -> str:
        response = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.headers,
            json={
                "student_id": student_id,
                "module_code": module,
                "presentation_code": presentation,
                "title": title,
            },
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["thread_id"]

    def _ask(self, thread_id: str, content: str):
        response = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={"content": content},
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def _messages(self, thread_id: str):
        response = self.client.get(
            f"/api/v1/assistant/threads/{thread_id}/messages", headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def _last_prompt(self) -> str:
        return self.prompts[-1][1]

    def test_create_thread_returns_full_contract(self):
        response = self.client.post(
            "/api/v1/assistant/threads",
            headers=self.headers,
            json={"student_id": "555001", "title": "Tra cứu rủi ro"},
        )

        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(set(body), {"thread_id", "title", "student_id", "created_at"})
        self.assertTrue(body["thread_id"].startswith("th-"))
        self.assertEqual(body["student_id"], "555001")
        self.assertEqual(body["title"], "Tra cứu rủi ro")

    def test_first_turn_prompt_has_no_history(self):
        thread_id = self._create_thread()

        self._ask(thread_id, "Câu hỏi một")

        prompt = self._last_prompt()
        self.assertIn("Câu hỏi một", prompt)
        self.assertNotIn("DỮ LIỆU LỊCH SỬ KHÔNG ĐÁNG TIN", prompt)

    def test_second_turn_includes_first_turn_once(self):
        thread_id = self._create_thread()
        self._ask(thread_id, "Câu hỏi một")

        self._ask(thread_id, "Câu hỏi hai")

        prompt = self._last_prompt()
        self.assertIn("Cố vấn: Câu hỏi một", prompt)
        self.assertIn("Trợ lý: Trả lời LLM", prompt)
        self.assertEqual(prompt.count("Câu hỏi hai"), 1)
        self.assertEqual(prompt.count("DỮ LIỆU LỊCH SỬ KHÔNG ĐÁNG TIN"), 1)

    def test_history_is_capped_at_six_messages(self):
        thread_id = self._create_thread()
        for word in ("một", "hai", "ba", "bốn", "năm", "sáu"):
            self._ask(thread_id, f"Câu hỏi {word}")

        prompt = self._last_prompt()

        self.assertIn("Cố vấn: Câu hỏi ba", prompt)
        self.assertIn("Trợ lý: Trả lời LLM", prompt)
        self.assertNotIn("Câu hỏi một", prompt)
        self.assertNotIn("Câu hỏi hai", prompt)
        self.assertEqual(prompt.count("Câu hỏi sáu"), 1)
        history_lines = [
            line for line in prompt.splitlines() if line.startswith(("Cố vấn: ", "Trợ lý: "))
        ]
        self.assertEqual(len(history_lines), 6)

    def test_history_is_scoped_to_the_current_thread(self):
        first = self._create_thread(title="Phiên A")
        self._ask(first, "Nội dung chỉ thuộc phiên A")
        second = self._create_thread(title="Phiên B")

        self._ask(second, "Câu hỏi phiên B")

        prompt = self._last_prompt()
        self.assertIn("Câu hỏi phiên B", prompt)
        self.assertNotIn("Nội dung chỉ thuộc phiên A", prompt)
        self.assertNotIn("DỮ LIỆU LỊCH SỬ KHÔNG ĐÁNG TIN", prompt)

    def test_messages_endpoint_contract_ordering_and_count(self):
        thread_id = self._create_thread()
        for word in ("một", "hai", "ba"):
            self._ask(thread_id, f"Câu hỏi {word}")

        body = self._messages(thread_id)

        self.assertEqual(body["thread_id"], thread_id)
        self.assertEqual(body["count"], 6)
        items = body["items"]
        self.assertEqual([item["sender_role"] for item in items], ["user", "assistant"] * 3)
        self.assertEqual(
            [item["created_at"] for item in items], sorted(i["created_at"] for i in items)
        )
        for item in items:
            self.assertTrue({"message_id", "sender_role", "content", "created_at"} <= set(item))
        for item in items:
            if item["sender_role"] != "assistant":
                continue
            self.assertEqual(item["generation_method"], "llm")
            self.assertEqual(item["validation_status"], "passed")
            self.assertEqual(item["citations"], ["ev-mt-1"])

    def test_turn_persistence_keeps_both_sides_in_order(self):
        thread_id = self._create_thread()
        self._ask(thread_id, "Câu hỏi một")
        self._ask(thread_id, "Câu hỏi hai")

        items = self._messages(thread_id)["items"]

        self.assertEqual(len(items), 4)
        self.assertEqual(items[0]["content"], "Câu hỏi một")
        self.assertEqual(items[1]["content"], "Trả lời LLM")
        self.assertEqual(items[2]["content"], "Câu hỏi hai")
        self.assertEqual(items[3]["content"], "Trả lời LLM")

    def test_student_scope_cannot_change_inside_a_thread(self):
        thread_id = self._create_thread()
        before = self._messages(thread_id)["count"]
        response = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={"content": "Xem giúp sinh viên 999999"},
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["error"], "student_scope_mismatch")
        self.assertEqual(self._messages(thread_id)["count"], before)

    def test_historical_fake_citation_does_not_become_valid_for_current_turn(self):
        thread_id = self._create_thread()
        with connect(self.db_path) as db:
            insert_assistant_message(
                db,
                thread_id=thread_id,
                sender_role="assistant",
                content="Câu trả lời cũ [evidence:ev-fake-old]",
                generation_method="llm",
                validation_status="passed",
            )
        provider = Mock(return_value="Dữ kiện cũ [evidence:ev-fake-old]")
        provider.model = "test-llm"
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self.client.post(
                f"/api/v1/assistant/threads/{thread_id}/messages",
                headers=self.headers,
                json={"content": "Hãy nhắc lại bằng chứng cũ"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("ev-fake-old", response.get_json()["citations"])
        self.assertNotIn("ev-fake-old", response.get_json()["content"])
        self.assertIn("ev-fake-old", provider.call_args.args[1])

    def test_idempotency_key_replays_saved_assistant_response(self):
        thread_id = self._create_thread()
        payload = {"content": "Câu hỏi idempotent", "idempotency_key": "retry-key-0001"}
        path = f"/api/v1/assistant/threads/{thread_id}/messages"
        first = self.client.post(path, headers=self.headers, json=payload)
        second = self.client.post(path, headers=self.headers, json=payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.get_json()["message_id"], second.get_json()["message_id"])
        self.assertEqual(len(self._messages(thread_id)["items"]), 2)
        self.assertEqual(len(self.prompts), 1)

    def test_idempotency_key_cannot_be_reused_for_different_content(self):
        thread_id = self._create_thread()
        path = f"/api/v1/assistant/threads/{thread_id}/messages"
        first = self.client.post(
            path,
            headers=self.headers,
            json={"content": "Câu hỏi gốc", "idempotency_key": "retry-key-0002"},
        )
        second = self.client.post(
            path,
            headers=self.headers,
            json={"content": "Câu hỏi khác", "idempotency_key": "retry-key-0002"},
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.get_json()["error"], "idempotency_key_reused")
        self.assertEqual(len(self._messages(thread_id)["items"]), 2)

    def test_idempotent_stream_replay_keeps_sse_contract(self):
        thread_id = self._create_thread()
        path = f"/api/v1/assistant/threads/{thread_id}/messages"
        body = {
            "content": "Câu hỏi stream retry",
            "stream": True,
            "idempotency_key": "retry-key-stream-1",
        }
        first = self.client.post(path, headers=self.headers, json=body)
        first.get_data(as_text=True)
        second = self.client.post(path, headers=self.headers, json=body)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertIn("text/event-stream", second.content_type)
        replay = second.get_data(as_text=True)
        for event_name in ("metadata", "token", "citations", "done"):
            self.assertIn(f"event: {event_name}", replay)
        self.assertEqual(len(self._messages(thread_id)["items"]), 2)

    def test_concurrent_turn_on_same_thread_is_rejected_before_writes(self):
        thread_id = self._create_thread()
        provider_started = threading.Event()
        release_provider = threading.Event()

        def slow_provider(_system, _prompt):
            provider_started.set()
            release_provider.wait(timeout=5)
            return "Phản hồi tuần tự hóa"

        slow_provider.model = "test-llm"
        path = f"/api/v1/assistant/threads/{thread_id}/messages"

        def first_request():
            with self.app.test_client() as client:
                return client.post(path, headers=self.headers, json={"content": "Lượt thứ nhất"})

        with (
            patch("learnguard.api.configured_assistant_provider", return_value=slow_provider),
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            pending = executor.submit(first_request)
            self.assertTrue(provider_started.wait(timeout=2))
            with self.app.test_client() as client:
                concurrent = client.post(
                    path,
                    headers=self.headers,
                    json={"content": "Lượt đồng thời"},
                )
            release_provider.set()
            completed = pending.result(timeout=5)

        self.assertEqual(completed.status_code, 200)
        self.assertEqual(concurrent.status_code, 409)
        self.assertEqual(concurrent.get_json()["error"], "request_in_progress")
        self.assertEqual(len(self._messages(thread_id)["items"]), 2)

    def test_provider_failure_persists_a_safe_reply(self):
        thread_id = self._create_thread()
        failing = Mock(side_effect=OSError("provider unavailable"))
        failing.model = "test-llm"

        with patch("learnguard.api.configured_assistant_provider", return_value=failing):
            message = self._ask(thread_id, "Câu hỏi khi LLM lỗi")

        self.assertEqual(message["generation_method"], "rule_template")
        self.assertEqual(message["validation_status"], "passed_fallback")
        items = self._messages(thread_id)["items"]
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["sender_role"], "user")
        self.assertEqual(items[1]["sender_role"], "assistant")

    def test_blank_content_is_rejected_without_persisting(self):
        thread_id = self._create_thread()

        response = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={"content": "   "},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(self._messages(thread_id)["count"], 0)

    def test_missing_content_field_is_rejected(self):
        thread_id = self._create_thread()

        response = self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(self._messages(thread_id)["count"], 0)

    def test_new_thread_has_empty_history(self):
        thread_id = self._create_thread()

        body = self._messages(thread_id)

        self.assertEqual(body, {"thread_id": thread_id, "items": [], "count": 0})

    def test_reloading_messages_keeps_history_stable(self):
        thread_id = self._create_thread()
        self._ask(thread_id, "Câu hỏi một")

        first = self._messages(thread_id)
        second = self._messages(thread_id)

        self.assertEqual(first, second)
        self.assertEqual(second["count"], 2)
        self.assertEqual(
            [item["content"] for item in second["items"]],
            ["Câu hỏi một", "Trả lời LLM"],
        )

    def test_switching_back_to_an_earlier_thread_keeps_its_own_history(self):
        first = self._create_thread(title="Phiên A")
        self._ask(first, "Câu hỏi A1")
        second = self._create_thread(title="Phiên B")
        self._ask(second, "Câu hỏi B1")

        self._ask(first, "Câu hỏi A2")

        prompt = self._last_prompt()
        self.assertIn("Cố vấn: Câu hỏi A1", prompt)
        self.assertIn("Trợ lý: Trả lời LLM", prompt)
        self.assertIn("Câu hỏi A2", prompt)
        self.assertNotIn("Câu hỏi B1", prompt)

    def test_history_is_handed_to_the_prompt_engine_when_it_accepts_it(self):
        thread_id = self._create_thread()
        self._ask(thread_id, "Câu hỏi một")
        received: dict = {}

        def engine(context, user_query, provider=None, chat_history=None):
            received["history"] = chat_history
            received["query"] = user_query
            received["provider"] = provider
            return {
                "content": "Trả lời từ engine",
                "citations": ["ev-mt-1"],
                "generation_method": "llm",
                "validation_status": "passed",
            }

        with patch("learnguard.assistant_context.execute_assistant_turn", engine):
            message = self._ask(thread_id, "Câu hỏi hai")

        self.assertEqual(message["content"], "Trả lời từ engine")
        self.assertEqual(received["query"], "Câu hỏi hai")
        self.assertEqual(
            received["history"],
            [
                {"role": "user", "content": "Câu hỏi một"},
                {"role": "assistant", "content": "Trả lời LLM"},
            ],
        )

    def test_generation_failure_leaves_no_pending_message(self):
        thread_id = self._create_thread()
        failing = Mock(side_effect=OSError("provider unavailable"))
        failing.model = "test-llm"

        with patch("learnguard.api.configured_assistant_provider", return_value=failing):
            self._ask(thread_id, "Câu hỏi khi LLM lỗi")

        with connect(self.db_path) as db:
            pending = db.execute(
                "SELECT COUNT(*) FROM assistant_messages "
                "WHERE thread_id=? AND validation_status='pending'",
                (thread_id,),
            ).fetchone()[0]
            statuses = [
                row["validation_status"]
                for row in db.execute(
                    "SELECT validation_status FROM assistant_messages "
                    "WHERE thread_id=? AND sender_role='assistant'",
                    (thread_id,),
                ).fetchall()
            ]

        self.assertEqual(pending, 0)
        self.assertEqual(statuses, ["passed_fallback"])


if __name__ == "__main__":
    unittest.main()
