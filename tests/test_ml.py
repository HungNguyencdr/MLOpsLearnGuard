import tempfile
import unittest
from pathlib import Path

import pandas as pd

from learnguard.api import create_app
from learnguard.contracts import FEATURE_SCHEMA_VERSION, FEATURES
from learnguard.db import connect, insert_predictions
from learnguard.ml import load_artifact, predict_rows, train, validate_snapshots


class MlTests(unittest.TestCase):
    def fixture(self):
        records = []
        for index in range(100):
            clicks = (index * 13) % 90
            features = {
                "vle_clicks_days_0_27": clicks,
                "vle_active_days_0_27": clicks // 5,
                "vle_clicks_week_1": clicks // 4,
                "vle_clicks_week_2": clicks // 4,
                "vle_clicks_week_3": clicks // 4,
                "vle_clicks_week_4": clicks - 3 * (clicks // 4),
            }
            records.append(
                {
                    "id_student": str(index),
                    "code_module": "AAA",
                    "code_presentation": "2014J",
                    "snapshot_id": f"snap-{index}",
                    "cutoff_day": 27,
                    "schema_version": FEATURE_SCHEMA_VERSION,
                    **features,
                    "target": int(clicks < 45),
                }
            )
        return pd.DataFrame(records)

    def test_training_artifact_and_inference(self):
        with tempfile.TemporaryDirectory() as temp:
            csv = Path(temp) / "features.csv"
            self.fixture().to_csv(csv, index=False)
            manifest_path = train(csv, Path(temp) / "models")
            model, manifest = load_artifact(manifest_path)
            self.assertIsNotNone(model)
            self.assertEqual(set(manifest["validation"]), {"logistic_regression", "lightgbm"})
            self.assertIn("test", manifest)
            self.assertEqual(
                len(set(manifest["split"]["train"]) & set(manifest["split"]["test"])), 0
            )
            predictions = predict_rows(self.fixture().drop(columns="target").head(2), manifest_path)
            self.assertEqual(len(predictions), 2)
            self.assertEqual(predictions[0].status, "READY")
            self.assertTrue(predictions[0].risk_factors)
            self.assertEqual(
                predictions[0].predicted_label,
                int(predictions[0].risk_score >= predictions[0].threshold),
            )
            incomplete = self.fixture().drop(columns="target").head(1).copy()
            incomplete.loc[incomplete.index[0], "vle_clicks_week_1"] = float("nan")
            abstained = predict_rows(incomplete, manifest_path)[0]
            self.assertEqual(abstained.status, "INSUFFICIENT_DATA")
            self.assertIsNone(abstained.risk_score)
            db_path = Path(temp) / "system.db"
            app = create_app(
                {"TESTING": True, "DB_PATH": str(db_path), "ADVISOR_TOKEN": "test-token"}
            )
            with connect(db_path) as db:
                inserted = insert_predictions(
                    db, predictions, manifest, "run-test", "idempotent-test", "request-test"
                )
            self.assertTrue(inserted)
            response = app.test_client().get(
                f"/api/v1/risk-predictions/{predictions[0].prediction_id}",
                headers={"Authorization": "Bearer test-token"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["risk_score"], predictions[0].risk_score)

    def test_reject_target_or_future_input(self):
        frame = self.fixture()
        self.assertEqual(set(FEATURES).issubset(frame.columns), True)
        frame["future_score"] = 99
        with self.assertRaises(ValueError):
            validate_snapshots(frame)


if __name__ == "__main__":
    unittest.main()
