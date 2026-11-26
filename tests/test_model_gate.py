import json
import time
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, recall_score, roc_auc_score

from learnguard.contracts import FEATURES


class TestModelGate(unittest.TestCase):
    """Automated CI quality gate for candidate model_pipeline.joblib."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root_dir = Path(__file__).resolve().parent.parent
        cls.model_path = cls.root_dir / "src" / "learnguard" / "model_pipeline.joblib"
        cls.golden_path = cls.root_dir / "tests" / "fixtures" / "golden_test.csv"
        cls.baseline_path = cls.root_dir / "tests" / "baseline_metrics.json"

        with cls.baseline_path.open("r", encoding="utf-8") as f:
            cls.baseline = json.load(f)

        cls.target_col = cls.baseline.get("target_column", "target")
        cls.pipeline = joblib.load(cls.model_path)
        cls.golden_df = pd.read_csv(cls.golden_path)

        cls.X_test = cls.golden_df.drop(columns=[cls.target_col])
        cls.y_test = cls.golden_df[cls.target_col].to_numpy()

    def test_01_artifacts_exist_and_non_empty(self) -> None:
        self.assertTrue(self.model_path.exists(), f"Missing model artifact: {self.model_path}")
        self.assertTrue(self.golden_path.exists(), f"Missing golden dataset: {self.golden_path}")
        self.assertGreater(len(self.golden_df), 0, "Golden test dataset is empty")

        missing_features = set(FEATURES) - set(self.X_test.columns)
        self.assertFalse(
            missing_features,
            f"Golden test dataset violates contracts.FEATURES, missing: {sorted(missing_features)}",
        )

    def test_02_inference_schema_and_latency(self) -> None:
        start_time = time.perf_counter()
        probs = self.pipeline.predict_proba(self.X_test)
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        self.assertEqual(probs.shape, (len(self.X_test), 2), "Expected binary probability output")
        self.assertFalse(np.isnan(probs).any(), "Model output contains NaN values")
        self.assertTrue(
            np.all((probs >= 0.0) & (probs <= 1.0)),
            "Predicted probabilities must be within [0, 1]",
        )
        self.assertLessEqual(
            elapsed_ms,
            self.baseline["max_latency_ms"],
            f"Batch inference too slow: {elapsed_ms:.2f}ms > {self.baseline['max_latency_ms']}ms",
        )

    def test_03_performance_exceeds_baseline(self) -> None:
        y_prob = self.pipeline.predict_proba(self.X_test)[:, 1]
        y_pred = (y_prob >= 0.5).astype(int)

        pr_auc = float(average_precision_score(self.y_test, y_prob))
        roc_auc = float(roc_auc_score(self.y_test, y_prob))
        recall = float(recall_score(self.y_test, y_pred, zero_division=0))

        self.assertGreaterEqual(
            pr_auc,
            self.baseline["pr_auc"],
            f"PR-AUC regression: {pr_auc:.4f} < {self.baseline['pr_auc']:.4f}",
        )
        self.assertGreaterEqual(
            roc_auc,
            self.baseline["roc_auc"],
            f"ROC-AUC regression: {roc_auc:.4f} < {self.baseline['roc_auc']:.4f}",
        )
        self.assertGreaterEqual(
            recall,
            self.baseline["recall"],
            f"Recall regression: {recall:.4f} < {self.baseline['recall']:.4f}",
        )


if __name__ == "__main__":
    unittest.main()
