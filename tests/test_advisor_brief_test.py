import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from learnguard.contracts import CUTOFF_DAY, FEATURE_SCHEMA_VERSION, FEATURES
from LLM_REP.advisor_brief_test import (
    _generate_briefs,
    _load_students,
    _normalize_host_ollama_url,
)


def _student(case_id, score, student_id):
    snapshot_id = f"snapshot-{case_id}"
    student_key = {
        "id_student": student_id,
        "code_module": "AAA",
        "code_presentation": "2013J",
    }
    features = {feature: 0 for feature in FEATURES}
    factor = {
        "feature": "vle_total_clicks",
        "observed_value": 0,
        "shap_value": 0.1,
        "evidence_id": f"evidence-{case_id}",
        "source_refs": [snapshot_id],
    }
    prediction = {
        "prediction_id": f"prediction-{case_id}",
        "status": "READY",
        "risk_score": score,
        "threshold": 0.4,
        "predicted_label": int(score >= 0.4),
        "cutoff_day": CUTOFF_DAY,
        "model_version": "test-model",
        "feature_snapshot_id": snapshot_id,
        "student_key": student_key,
        "risk_factors": [factor],
        "limitations": [],
        "features": features,
        "shap": {
            "explained_class": "at_risk",
            "output_space": "raw",
            "base_value": 0.3,
            "contribution_scope": "top_k",
        },
    }
    return {
        "case_id": case_id,
        "risk_band": "above_threshold" if score > 0.4 else "below_threshold",
        "student_key": student_key,
        "prediction": prediction,
        "source": {"feature_schema_version": FEATURE_SCHEMA_VERSION},
    }


class AdvisorBriefTestTests(unittest.TestCase):
    def test_input_requires_real_docker_export_and_current_schema(self):
        payload = {
            "real_student_records": True,
            "run": {"feature_schema_version": FEATURE_SCHEMA_VERSION},
            "students": [_student("above-001", 0.7, "1001")],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "students.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            loaded, students = _load_students(path)

        self.assertEqual(loaded, payload)
        self.assertEqual(len(students), 1)

    def test_script_generates_only_advisor_brief_records(self):
        item = _student("above-001", 0.7, "1001")

        briefs = _generate_briefs([item], provider=None)

        self.assertEqual(briefs[0]["student_key"]["id_student"], "1001")
        self.assertEqual(briefs[0]["brief"]["status"], "BRIEF_FALLBACK")
        self.assertEqual(briefs[0]["brief"]["validation_status"], "provider_disabled")

    def test_windows_host_endpoint_is_normalized_for_host_python(self):
        with (
            patch.dict(
                "os.environ",
                {
                    "LEARNGUARD_OPENSOURCE_BASE_URL": (
                        "http://host.docker.internal:11434/v1"
                    )
                },
                clear=True,
            ),
            patch("LLM_REP.advisor_brief_test.os.name", "nt"),
        ):
            normalized = _normalize_host_ollama_url()

            self.assertTrue(normalized)
            self.assertEqual(
                os.environ["LEARNGUARD_OPENSOURCE_BASE_URL"],
                "http://127.0.0.1:11434/v1",
            )


if __name__ == "__main__":
    unittest.main()
