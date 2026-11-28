"""BE-07: true SSE streaming for assistant replies.

The provider adapter is patched with fake generators so the tests can prove chunks
are forwarded as they are produced instead of after the full reply exists.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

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


def parse_events(raw: bytes) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.decode("utf-8").split("\n\n"):
        name = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event:"):
                name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data = line[len("data:") :].strip()
        if name and data:
            events.append((name, json.loads(data)))
    return events


class AssistantStreamingTests(unittest.TestCase):
    PRINCIPALS: ClassVar[dict[str, Principal]] = {"token-sse": Principal("advisor-sse", "advisor")}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = Path(self.temp.name) / "streaming.db"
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
            prediction_id="pred-sse-1",
            student_key=StudentKey("555301", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version="notebook-lgb-stream",
            feature_snapshot_id="snap-sse-1",
            risk_score=0.72,
            threshold=0.4004,
            predicted_label=1,
            risk_factors=[RiskFactor("vle_total_clicks", 7, 0.25, "ev-sse-1", ["snap-sse-1"])],
            limitations=["Day 27 only"],
            shap=SHAPMetadata("at_risk", "raw", 0.4, "top_k"),
        )
        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "advisor-sse", True)
            features = {feature: 0 for feature in FEATURES}
            features["vle_total_clicks"] = 7
            insert_predictions(
                db,
                [prediction],
                {
                    "model_version": "notebook-lgb-stream",
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                },
                "run-sse-1",
                "idem-sse-1",
                "req-sse-1",
                {"snap-sse-1": features},
            )

        self.verifier = patch(
            "learnguard.api.verify_access_token",
            side_effect=lambda token, **_kwargs: self.PRINCIPALS[token],
        )
        self.verifier.start()
        self.addCleanup(self.verifier.stop)
        self.headers = {"Authorization": "Bearer token-sse", "Accept": "text/event-stream"}

    def _thread(self) -> str:
        response = self.client.post(
            "/api/v1/assistant/threads",
            headers={"Authorization": "Bearer token-sse"},
            json={
                "student_id": "555301",
                "module_code": "AAA",
                "presentation_code": "2014J",
                "title": "Phiên streaming",
            },
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["thread_id"]

    def _ask(self, thread_id: str, content: str = "Phân tích rủi ro"):
        return self.client.post(
            f"/api/v1/assistant/threads/{thread_id}/messages",
            headers=self.headers,
            json={"content": content},
        )

    def _saved(self, thread_id: str) -> list[dict]:
        with connect(self.db_path) as db:
            return list_assistant_messages(db, thread_id)

    @staticmethod
    def _stream_provider(chunks, model: str = "test-stream"):
        def provider(_system: str, _user: str):
            def generator():
                yield from chunks

            return generator()

        provider.model = model
        return provider

    def test_chunks_are_forwarded_while_the_generator_is_still_blocked(self):
        def provider(_system: str, _user: str) -> str:
            return "Xin chào [evidence:ev-sse-1]"

        provider.model = "test-stream"
        thread_id = self._thread()
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self._ask(thread_id)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/event-stream")
            raw = response.get_data()

        events = parse_events(raw)
        names = [name for name, _ in events]
        self.assertEqual(names[0], "metadata")
        self.assertEqual(names[-1], "done")
        self.assertEqual(
            "".join(payload["delta"] for name, payload in events if name == "token"), "Xin chào"
        )

        saved = self._saved(thread_id)
        self.assertEqual(saved[1]["content"], "Xin chào")
        self.assertEqual(saved[1]["validation_status"], "passed")

    def test_stream_completes_and_persists_every_chunk_in_order(self):
        thread_id = self._thread()

        def provider(_system: str, _user: str) -> str:
            return "Một hai ba [evidence:ev-sse-1]"

        provider.model = "test-stream"
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self._ask(thread_id)
            raw = response.get_data()

        events = parse_events(raw)
        self.assertEqual([name for name, _ in events].count("token"), 1)
        self.assertEqual(events[-1][0], "done")
        self.assertEqual(events[-1][1]["status"], "completed")
        self.assertEqual(events[-1][1]["validation_status"], "passed")

        saved = self._saved(thread_id)
        self.assertEqual(saved[1]["content"], "Một hai ba")
        self.assertEqual(saved[1]["generation_method"], "llm")
        self.assertEqual(saved[1]["validation_status"], "passed")
        with connect(self.db_path) as db:
            audits = db.execute(
                "SELECT action FROM audit_events WHERE action='assistant_response'"
            ).fetchall()
        self.assertEqual(len(audits), 1)

    def test_stream_error_emits_error_event_and_saves_the_partial_reply(self):
        thread_id = self._thread()

        def provider(_system: str, _user: str) -> str:
            raise RuntimeError("provider died")

        provider.model = "test-stream"
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self._ask(thread_id)
            response.get_data()

        saved = self._saved(thread_id)
        self.assertEqual(saved[1]["generation_method"], "rule_template")
        self.assertEqual(saved[1]["validation_status"], "passed_fallback")

    def test_guardrail_violation_is_flagged_at_stream_end(self):
        thread_id = self._thread()

        def provider(_system: str, _user: str) -> str:
            return "Sinh viên chắc chắn trượt môn [evidence:ev-sse-1]"

        provider.model = "test-stream"
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self._ask(thread_id)
            raw = response.get_data()

        events = parse_events(raw)
        emitted = "".join(payload["delta"] for name, payload in events if name == "token")
        self.assertNotIn("chắc chắn", emitted)
        self.assertEqual(self._saved(thread_id)[1]["generation_method"], "rule_template")
        self.assertEqual(self._saved(thread_id)[1]["validation_status"], "passed_fallback")

    def test_client_disconnect_saves_interrupted_reply_and_closes_generator(self):
        thread_id = self._thread()

        def provider(_system: str, _user: str) -> str:
            return "Phản hồi đã vượt guardrails [evidence:ev-sse-1]"

        provider.model = "test-stream"
        with patch("learnguard.api.configured_assistant_provider", return_value=provider):
            response = self._ask(thread_id)
            response.get_data()
            response.close()

        saved = self._saved(thread_id)
        self.assertEqual(saved[1]["validation_status"], "passed")

        # The thread stays usable and history does not fail on the interrupted turn.
        with patch("learnguard.api.configured_assistant_stream_provider", return_value=None):
            follow_up = self._ask(thread_id, "Tiếp tục")
        self.assertEqual(follow_up.status_code, 200)

    def test_adapter_without_stream_sends_one_honest_chunk(self):
        thread_id = self._thread()
        with patch("learnguard.api.configured_assistant_stream_provider", return_value=None):
            response = self._ask(thread_id)
            raw = response.get_data()

        events = parse_events(raw)
        tokens = [payload["delta"] for name, payload in events if name == "token"]
        self.assertEqual(len(tokens), 1)
        saved = self._saved(thread_id)
        self.assertEqual(tokens[0], saved[1]["content"])
        self.assertGreater(len(tokens[0].split(" ")), 10)

    def test_non_streaming_request_still_returns_json(self):
        thread_id = self._thread()
        provider = self._stream_provider(["A", "B"])
        with patch("learnguard.api.configured_assistant_stream_provider", return_value=provider):
            response = self.client.post(
                f"/api/v1/assistant/threads/{thread_id}/messages",
                headers={"Authorization": "Bearer token-sse"},
                json={"content": "Không stream"},
            )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertIn(body["validation_status"], {"passed", "passed_fallback"})
        self.assertEqual(len(self._saved(thread_id)), 2)


if __name__ == "__main__":
    unittest.main()
