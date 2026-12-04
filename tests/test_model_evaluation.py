"""Regression and integration tests for the four Kaggle-exported pipelines.

Covers the evaluation harness (``scripts/evaluate_models.py``) and the real
inference path (``learnguard.ml_service``) without touching the production
artifact: candidates are injected by patching ``ml_service.artifact_path`` and
``ml_service.DEFAULT_THRESHOLD`` for the duration of a test.
"""

import hashlib
import json
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from learnguard.contracts import FEATURES  # noqa: E402  (after sys.path setup)
MODELS_DIR = ROOT / "joblib"
GOLDEN_PATH = ROOT / "tests" / "fixtures" / "golden_test.csv"
REPORTS_DIR = ROOT / "reports" / "model_evaluation"
PRODUCTION_ARTIFACT = ROOT / "src" / "learnguard" / "model_pipeline.joblib"
PRODUCTION_SHA256 = "4732ce05bf02ad68959ccbd0001d1e4d40cb84886b66f7d1704890c9db395b0c"

CANDIDATES = {
    "Logistic Regression": ("lr_pipeline.joblib", 0.459909),
    "Random Forest": ("rf_pipeline.joblib", 0.354556),
    "XGBoost": ("xgb_pipeline.joblib", 0.387698),
    "LightGBM": ("lgb_pipeline.joblib", 0.393305),
}
FEATURE_SET = frozenset(FEATURES)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def candidate_serving(model_path: Path, threshold: float):
    """Point the real inference adapter at a candidate artifact, then restore it."""
    from learnguard import ml_service

    original_path = ml_service.artifact_path
    original_threshold = ml_service.DEFAULT_THRESHOLD
    ml_service.artifact_path = lambda: model_path
    ml_service.DEFAULT_THRESHOLD = threshold
    try:
        yield ml_service
    finally:
        ml_service.artifact_path = original_path
        ml_service.DEFAULT_THRESHOLD = original_threshold


class TestCandidatePipelines(unittest.TestCase):
    """Phase 2 + Phase 3 guarantees: every artifact loads and scores identically."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = pd.read_csv(GOLDEN_PATH)
        cls.feature_names = [column for column in cls.golden.columns if column != "target"]
        cls.y_true = cls.golden["target"].to_numpy().astype(int)
        cls.pipelines = {}
        for name, (filename, _threshold) in CANDIDATES.items():
            cls.pipelines[name] = joblib.load(MODELS_DIR / filename)

    def test_01_all_candidates_present(self) -> None:
        for _name, (filename, _threshold) in CANDIDATES.items():
            self.assertTrue((MODELS_DIR / filename).is_file(), f"missing {filename}")

    def test_02_all_candidates_are_pipelines_with_predict_proba(self) -> None:
        for name, pipeline in self.pipelines.items():
            with self.subTest(model=name):
                self.assertEqual(list(pipeline.named_steps), ["preprocessor", "classifier"])
                self.assertTrue(hasattr(pipeline, "predict_proba"))
                self.assertEqual(
                    [int(c) for c in pipeline.named_steps["classifier"].classes_], [0, 1]
                )

    def test_03_input_schema_matches_contract_without_target(self) -> None:
        # Artifacts keep the notebook's column order, which equals the golden CSV order and
        # differs from contracts.FEATURES only by the last two assessment columns.
        for name, pipeline in self.pipelines.items():
            with self.subTest(model=name):
                names = [str(column) for column in pipeline.feature_names_in_]
                self.assertNotIn("target", names)
                self.assertEqual(names, self.feature_names)
                self.assertEqual(set(names), FEATURE_SET)
                self.assertEqual(len(names), 33)

    def test_04_probabilities_are_finite_and_bounded(self) -> None:
        for name, pipeline in self.pipelines.items():
            with self.subTest(model=name):
                probabilities = pipeline.predict_proba(
                    self.golden.loc[:, self.feature_names]
                )
                self.assertEqual(probabilities.shape, (len(self.golden), 2))
                positive = probabilities[:, 1]
                self.assertTrue(np.isfinite(positive).all())
                self.assertTrue(((positive >= 0.0) & (positive <= 1.0)).all())
                np.testing.assert_allclose(probabilities.sum(axis=1), 1.0, atol=1e-6)

    def test_05_thresholds_are_applied_exactly(self) -> None:
        benchmark = pd.read_csv(REPORTS_DIR / "benchmark_results.csv").set_index("model")
        for name, (filename, threshold) in CANDIDATES.items():
            with self.subTest(model=name):
                probabilities = self.pipelines[name].predict_proba(
                    self.golden.loc[:, self.feature_names]
                )[:, 1]
                predictions = (probabilities >= threshold).astype(int)
                self.assertEqual(float(benchmark.loc[name, "threshold"]), threshold)
                self.assertEqual(int(benchmark.loc[name, "tp"]), int(((predictions == 1) & (self.y_true == 1)).sum()))
                self.assertEqual(int(benchmark.loc[name, "fp"]), int(((predictions == 1) & (self.y_true == 0)).sum()))
                self.assertEqual(int(benchmark.loc[name, "fn"]), int(((predictions == 0) & (self.y_true == 1)).sum()))
                self.assertEqual(int(benchmark.loc[name, "tn"]), int(((predictions == 0) & (self.y_true == 0)).sum()))

    def test_06_repeated_inference_is_deterministic(self) -> None:
        for name, pipeline in self.pipelines.items():
            with self.subTest(model=name):
                inputs = self.golden.loc[:, self.feature_names]
                threshold = CANDIDATES[name][1]
                first = pipeline.predict_proba(inputs)[:, 1]
                again = pipeline.predict_proba(inputs)[:, 1]
                reloaded = joblib.load(
                    MODELS_DIR / CANDIDATES[name][0]
                ).predict_proba(inputs)[:, 1]
                # RandomForest averages trees across threads, so repeated calls differ by
                # ~1 ulp; everything must still agree to 1e-12 and flag identically.
                np.testing.assert_allclose(first, again, rtol=0, atol=1e-12)
                np.testing.assert_allclose(first, reloaded, rtol=0, atol=1e-12)
                if name != "Random Forest":
                    np.testing.assert_array_equal(first, again)
                    np.testing.assert_array_equal(first, reloaded)
                np.testing.assert_array_equal(
                    (first >= threshold).astype(int), (again >= threshold).astype(int)
                )

    def test_07_benchmark_metrics_reproduce_from_predictions_csv(self) -> None:
        predictions = pd.read_csv(REPORTS_DIR / "golden_test_predictions.csv")
        benchmark = pd.read_csv(REPORTS_DIR / "benchmark_results.csv").set_index("model")
        np.testing.assert_array_equal(
            predictions["target"].to_numpy(), self.y_true, err_msg="shared test rows changed"
        )
        for name in CANDIDATES:
            slug = name.lower().replace(" ", "_")
            with self.subTest(model=name):
                probabilities = predictions[f"prob_{slug}"].to_numpy()
                self.assertAlmostEqual(
                    float(benchmark.loc[name, "pr_auc"]),
                    float(average_precision_score(self.y_true, probabilities)),
                    places=10,
                )
                self.assertAlmostEqual(
                    float(benchmark.loc[name, "roc_auc"]),
                    float(roc_auc_score(self.y_true, probabilities)),
                    places=10,
                )
                threshold = float(predictions[f"threshold_{slug}"].iloc[0])
                self.assertEqual(threshold, CANDIDATES[name][1])
                binary = (probabilities >= threshold).astype(int)
                np.testing.assert_array_equal(predictions[f"pred_{slug}"].to_numpy(), binary)
                self.assertAlmostEqual(
                    float(benchmark.loc[name, "alert_rate"]), float(binary.mean()), places=10
                )

    def test_08_artifact_integrity_report_matches_disk(self) -> None:
        integrity = json.loads((REPORTS_DIR / "artifact_integrity.json").read_text(encoding="utf-8"))
        self.assertTrue(
            all(integrity["checks"].values()),
            {key: value for key, value in integrity["checks"].items() if not value},
        )
        for name, (filename, threshold) in CANDIDATES.items():
            with self.subTest(model=name):
                record = integrity["models"][name]
                self.assertEqual(record["sha256"], sha256_file(MODELS_DIR / filename))
                self.assertTrue(record["notebook_prefix_matches"])
                self.assertEqual(record["manifest_threshold"], threshold)


class TestInferencePathCompatibility(unittest.TestCase):
    """Phase 5 + Phase 6: candidates drive the real adapter, production stays put."""

    @classmethod
    def setUpClass(cls) -> None:
        from learnguard.contracts import CUTOFF_DAY, FEATURE_SCHEMA_VERSION

        golden = pd.read_csv(GOLDEN_PATH).head(24)
        cls.feature_names = [column for column in golden.columns if column != "target"]
        cls.frame = golden.copy()
        cls.frame.insert(0, "id_student", [f"S{index:04d}" for index in range(len(golden))])
        cls.frame.insert(1, "code_module", "MOD")
        cls.frame.insert(2, "code_presentation", "2014J")
        cls.frame.insert(3, "snapshot_id", [f"snap-{index:04d}" for index in range(len(golden))])
        cls.frame["cutoff_day"] = CUTOFF_DAY
        cls.frame["schema_version"] = FEATURE_SCHEMA_VERSION
        cls.raw_inputs = golden.loc[:, cls.feature_names]

    def test_01_every_candidate_scores_through_ml_service(self) -> None:
        for name, (filename, threshold) in CANDIDATES.items():
            with self.subTest(model=name):
                expected = joblib.load(MODELS_DIR / filename).predict_proba(self.raw_inputs)[:, 1]
                with candidate_serving(MODELS_DIR / filename, threshold) as service:
                    predictions = service.predict_rows(self.frame)
                self.assertEqual(len(predictions), len(self.frame))
                for index, prediction in enumerate(predictions):
                    self.assertEqual(prediction.status, "READY")
                    self.assertAlmostEqual(prediction.risk_score, float(expected[index]), places=10)
                    self.assertEqual(prediction.threshold, threshold)
                    self.assertEqual(
                        prediction.predicted_label, int(expected[index] >= threshold)
                    )

    def test_02_candidate_scores_match_direct_predictions(self) -> None:
        with candidate_serving(MODELS_DIR / "lgb_pipeline.joblib", 0.393305) as service:
            scores = service.score_frame(self.frame)
        direct = joblib.load(MODELS_DIR / "lgb_pipeline.joblib").predict_proba(self.raw_inputs)[:, 1]
        np.testing.assert_allclose(scores["class_1_probability"].to_numpy(), direct, rtol=0, atol=1e-12)
        self.assertIn("model_version", scores.columns)

    def test_03_production_artifact_is_untouched(self) -> None:
        self.assertEqual(sha256_file(PRODUCTION_ARTIFACT), PRODUCTION_SHA256)
        from learnguard.ml_service import DEFAULT_THRESHOLD, load_pipeline, serving_info

        self.assertEqual(DEFAULT_THRESHOLD, 0.4004)
        info = serving_info()
        self.assertTrue(info["artifact_present"])
        self.assertEqual(info["artifact_sha256"], PRODUCTION_SHA256)
        self.assertNotEqual(
            info["artifact_sha256"], sha256_file(MODELS_DIR / "lgb_pipeline.joblib")
        )
        self.assertTrue(hasattr(load_pipeline(), "predict_proba"))

    def test_04_production_inference_output_unchanged(self) -> None:
        from learnguard.ml_service import predict_rows

        golden = pd.read_csv(GOLDEN_PATH).head(5)
        frame = golden.copy()
        frame.insert(0, "id_student", [f"P{index}" for index in range(len(golden))])
        frame.insert(1, "code_module", "MOD")
        frame.insert(2, "code_presentation", "2014J")
        frame.insert(3, "snapshot_id", [f"prod-{index}" for index in range(len(golden))])
        frame["cutoff_day"] = 27
        frame["schema_version"] = "oulad-notebook-day27-v2"
        predictions = predict_rows(frame)
        self.assertEqual([p.status for p in predictions], ["READY"] * len(frame))
        self.assertEqual(
            [p.threshold for p in predictions], [0.4004] * len(frame)
        )
        expected = joblib.load(PRODUCTION_ARTIFACT).predict_proba(
            golden.loc[:, self.feature_names]
        )[:, 1]
        for index, prediction in enumerate(predictions):
            self.assertAlmostEqual(prediction.risk_score, float(expected[index]), places=10)


if __name__ == "__main__":
    unittest.main()
