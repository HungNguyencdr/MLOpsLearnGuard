import io
import tempfile
import unittest
from contextlib import redirect_stderr
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from jsonschema import ValidationError

from learnguard import ml_service
from learnguard.api import create_app
from learnguard.cli import main as cli_main
from learnguard.contracts import (
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    RiskFactor,
    RiskPrediction,
    SHAPMetadata,
    StudentKey,
    validate_prediction_schema,
)
from learnguard.db import connect, insert_predictions, list_cohorts
from learnguard.ml_service import (
    model_manifest,
    predict_rows,
    score_frame,
    serving_info,
    validate_snapshots,
)


class MlTests(unittest.TestCase):
    def fixture(self):
        features = {name: 0 for name in FEATURES}
        features.update(
            gender="F",
            region="East Anglian Region",
            highest_education="A Level or Equivalent",
            imd_band="0-10%",
            age_band="0-35",
            disability="N",
        )
        return pd.DataFrame(
            [
                {
                    "id_student": "1",
                    "code_module": "AAA",
                    "code_presentation": "2014J",
                    "snapshot_id": "snap-1",
                    "cutoff_day": 27,
                    "schema_version": FEATURE_SCHEMA_VERSION,
                    **features,
                }
            ]
        )

    def test_packaged_model_prediction_and_api(self):
        frame = self.fixture()
        predictions = predict_rows(frame)
        prediction = predictions[0]
        self.assertEqual(prediction.status, "READY")
        self.assertTrue(prediction.model_version.startswith("notebook-"))
        self.assertEqual(prediction.threshold, 0.4004)
        self.assertEqual(len(prediction.risk_factors), 3)
        self.assertEqual(prediction.predicted_label, int(prediction.risk_score >= 0.4004))
        validate_prediction_schema(prediction.to_dict())
        with tempfile.TemporaryDirectory() as temp:
            db_path = Path(temp) / "system.db"
            app = create_app(
                {"TESTING": True, "DB_PATH": str(db_path), "ADVISOR_TOKEN": "test-token"}
            )
            with connect(db_path) as db:
                old = replace(
                    prediction,
                    prediction_id="legacy-prediction",
                    model_version="legacy-demo",
                    risk_factors=[],
                )
                self.assertTrue(
                    insert_predictions(
                        db,
                        [old],
                        {"model_version": "legacy-demo", "feature_schema_version": "legacy"},
                        "run-old",
                        "old-test",
                        "request-old",
                    )
                )
                self.assertTrue(
                    insert_predictions(
                        db,
                        predictions,
                        model_manifest("fixture-sha"),
                        "run-test",
                        "idempotent-test",
                        "request-test",
                    )
                )
                self.assertEqual(list_cohorts(db)[0]["total_count"], 1)
            response = app.test_client().get(
                f"/api/v1/risk-predictions/{prediction.prediction_id}",
                headers={"Authorization": "Bearer test-token"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["risk_score"], prediction.risk_score)

    def test_schema_guard(self):
        frame = self.fixture()
        validate_snapshots(frame)
        frame["future_score"] = 99
        with self.assertRaisesRegex(ValueError, "unapproved"):
            validate_snapshots(frame)

    def test_prediction_output_json_schema_validation(self):
        prediction = RiskPrediction(
            prediction_id="pred-schema-test",
            student_key=StudentKey("1", "AAA", "2014J"),
            cutoff_day=27,
            status="READY",
            model_version="notebook-lgb-test",
            feature_snapshot_id="snap-1",
            risk_score=0.73,
            predicted_label=1,
            threshold=0.4004,
            risk_factors=[RiskFactor("vle_total_clicks", 12, 0.18, "ev-1", ["snap-1"])],
            shap=SHAPMetadata("at_risk", "raw", -0.42, "top_k"),
        )
        payload = prediction.to_dict()
        validate_prediction_schema(payload)

        payload["risk_score"] = "0.73"
        with self.assertRaises(ValidationError):
            validate_prediction_schema(payload)

    def test_missing_artifact_never_produces_mock_scores(self):
        frame = self.fixture()
        with patch("learnguard.ml_service.artifact_path", return_value=Path("missing.joblib")):
            self.assertEqual(serving_info()["mode"], "unavailable")
            with self.assertRaisesRegex(FileNotFoundError, "model artifact missing"):
                predict_rows(frame)
            with self.assertRaisesRegex(FileNotFoundError, "model artifact missing"):
                score_frame(frame)
            with self.assertRaisesRegex(FileNotFoundError, "model artifact missing"):
                model_manifest("fixture-sha")

    def test_cli_rejects_legacy_model_selector(self):
        error = io.StringIO()
        with (
            patch("sys.argv", ["learnguard", "batch-predict", "--model", "lr"]),
            redirect_stderr(error),
            self.assertRaises(SystemExit) as exit_status,
        ):
            cli_main()
        self.assertEqual(exit_status.exception.code, 2)
        self.assertIn("unrecognized arguments: --model lr", error.getvalue())


if __name__ == "__main__":
    unittest.main()
