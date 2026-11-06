from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

# Ensure worktree's src is used even if an editable install exists in site-packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from learnguard.api import create_app
from learnguard.contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    RiskFactor,
    RiskPrediction,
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
)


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
                RiskFactor("assess_avg_score", 42.5, 0.285, "ev-assess-avg-02"),
            ],
            limitations=["Day 27 only"],
        )
        with connect(self.db_path) as db:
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
        },
        clear=True,
    )
    @patch("learnguard.advisor.requests.post")
    def test_chat_api_calls_gemini_and_persists_generation_metadata(self, post: Mock):
        """A chat request with a prediction calls Gemini and persists its validated result."""
        answer = (
            "Tương tác trang chủ ghi nhận 4 lượt "
            "[evidence:ev-vle-homepage-01]. Cố vấn có thể trao đổi để xác minh thêm."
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
        expected_content = (
            "Tương tác trang chủ ghi nhận 4 lượt. Cố vấn có thể trao đổi để xác minh thêm."
        )
        self.assertEqual(message["content"], expected_content)
        self.assertEqual(message["generation_method"], "llm")
        self.assertEqual(message["provider_model"], "unit-test-gemini")
        self.assertEqual(message["validation_status"], "passed")
        self.assertEqual(message["citations"], ["ev-vle-homepage-01"])
        post.assert_called_once()

        request = post.call_args.kwargs
        self.assertIn("Vì sao rủi ro cao?", request["json"]["contents"][0]["parts"][0]["text"])
        self.assertIn("ev-vle-homepage-01", request["json"]["contents"][0]["parts"][0]["text"])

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
            rows = db.execute("SELECT action, entity_type FROM audit_events").fetchall()
            actions = [r["action"] for r in rows]
            self.assertIn("assistant_thread.created", actions)
            self.assertIn("assistant_query", actions)
            self.assertIn("assistant_response", actions)
            self.assertIn("assistant_feedback", actions)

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


if __name__ == "__main__":
    unittest.main()
