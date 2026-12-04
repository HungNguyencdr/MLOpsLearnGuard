import unittest

from learnguard.contracts import CUTOFF_DAY, FEATURE_SCHEMA_VERSION, FEATURES
from LLM_REP.random_student import _export_records, _selection_query, _verify_record


def _record(case_id, risk_band, score, student_id):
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
        "predicted_label": int(score > 0.4),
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
        "risk_band": risk_band,
        "prediction": prediction,
        "source": {
            "run_id": "run-test",
            "snapshot_id": snapshot_id,
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "dataset_version": "oulad-test",
            "source_dataset_sha256": "a" * 64,
            "snapshot_student_key": student_key,
        },
        "_db_evidence": [factor.copy()],
    }


class RandomStudentTests(unittest.TestCase):
    def test_query_reads_real_docker_prediction_tables_and_uses_strict_bands(self):
        query = _selection_query(per_band=50, seed=27)

        self.assertIn("FROM risk_predictions", query)
        self.assertIn("JOIN feature_snapshots", query)
        self.assertIn("JOIN latest_run", query)
        self.assertIn("risk_score > threshold", query)
        self.assertIn("risk_score <> threshold", query)
        self.assertNotIn("synthetic", query.lower())

    def test_record_requires_matching_snapshot_and_persisted_evidence(self):
        record = _record("above-001", "above_threshold", 0.7, "1001")

        verified = _verify_record(record, "above-001")

        self.assertEqual(verified["risk_band"], "above_threshold")
        self.assertEqual(verified["student_key"]["id_student"], "1001")
        self.assertNotIn("_db_evidence", verified)

    def test_record_rejects_mismatched_database_evidence(self):
        record = _record("above-001", "above_threshold", 0.7, "1001")
        record["_db_evidence"][0]["observed_value"] = 99

        with self.assertRaisesRegex(ValueError, "persisted evidence differs"):
            _verify_record(record, "above-001")

    def test_export_rejects_scores_equal_to_threshold(self):
        record = _record("equal-001", "above_threshold", 0.4, "1001")

        with self.assertRaisesRegex(ValueError, "strictly match"):
            _verify_record(record, "equal-001")

    def test_export_assigns_opaque_case_ids_and_exact_band_counts(self):
        query_result = {
            "run": {"run_id": "run-test"},
            "eligible_counts": {"above_threshold": 1, "below_threshold": 1},
            "students": [
                _record("above-db", "above_threshold", 0.7, "1001"),
                _record("below-db", "below_threshold", 0.2, "1002"),
            ],
        }

        exported = _export_records(query_result, per_band=1)

        self.assertEqual(
            {record["case_id"] for record in exported}, {"above-001", "below-001"}
        )
        self.assertEqual(len({record["student_key"]["id_student"] for record in exported}), 2)


if __name__ == "__main__":
    unittest.main()
