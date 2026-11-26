import os
import unittest
from unittest.mock import patch

import pandas as pd
import sklearn

from learnguard.contracts import FEATURES
from learnguard.pretrained import (
    load_pretrained_model,
    pretrained_manifest,
    score_pretrained_models,
)

IN_CI = bool(os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"))


class PretrainedModelTests(unittest.TestCase):
    def sample_input(self):
        registry = pretrained_manifest()
        features = set(registry["features"])
        for entry in registry["models"].values():
            features.update(entry.get("features") or ())
        row = {name: 0 for name in features}
        row.update(
            {
                "gender": "F",
                "region": "East Anglian Region",
                "highest_education": "A Level or Equivalent",
                "imd_band": "0-10%",
                "age_band": "0-35",
                "disability": "N",
            }
        )
        return pd.DataFrame([{"id_student": "example-001", **row}])

    def test_registry_records_notebook_schema_and_checksums(self):
        registry = pretrained_manifest()
        self.assertEqual(len(registry["features"]), 33)
        self.assertTrue(registry["training_cutoff_verified"])
        self.assertTrue(registry["target_semantics_verified"])
        self.assertEqual(registry["thresholds"]["lgb"], 0.4004)
        # Legacy pickles keep assess_avg_score; the app now serves CMA-only scores.
        self.assertEqual(set(registry["features"]) - set(FEATURES), {"assess_avg_score"})
        for name in ("lgb", "lr", "rf", "xgb"):
            self.assertEqual(len(registry["models"][name]["sha256"]), 64)

    def test_rejects_incomplete_input_and_outcome_fields(self):
        with self.assertRaisesRegex(ValueError, "missing features"):
            score_pretrained_models(pd.DataFrame([{"vle_total_clicks": 0}]))
        with self.assertRaisesRegex(ValueError, "target/outcome"):
            score_pretrained_models(self.sample_input().assign(target=1))

    def test_rejects_modified_artifact(self):
        registry = pretrained_manifest()
        registry["models"]["lgb"]["sha256"] = "0" * 64
        with (
            patch("learnguard.pretrained.pretrained_manifest", return_value=registry),
            patch.object(sklearn, "__version__", registry["runtime_sklearn_version"]),
            self.assertRaisesRegex(ValueError, "checksum mismatch"),
        ):
            load_pretrained_model("lgb")

    def test_rejects_incompatible_sklearn_runtime(self):
        with (
            patch.object(sklearn, "__version__", "0.0"),
            self.assertRaisesRegex(RuntimeError, "requires scikit-learn 1.6.1"),
        ):
            load_pretrained_model("lgb")

    def test_scores_both_models_without_claiming_day27_risk(self):
        registry = pretrained_manifest()
        if sklearn.__version__ != registry["runtime_sklearn_version"]:
            message = f"requires scikit-learn {registry['runtime_sklearn_version']}"
            if IN_CI:
                self.fail(message)
            self.skipTest(message)
        result = score_pretrained_models(self.sample_input())
        self.assertEqual(result["id_student"].tolist(), ["example-001"])
        self.assertEqual(result["row_number"].tolist(), [1])
        self.assertEqual(
            {"lgb_class_1_probability", "lr_class_1_probability"} & set(result),
            {"lgb_class_1_probability", "lr_class_1_probability"},
        )
        self.assertNotIn("risk_score", result)
        self.assertNotIn("predicted_label", result)
        for name in ("lgb", "lr"):
            self.assertGreaterEqual(result.loc[0, f"{name}_class_1_probability"], 0)
            self.assertLessEqual(result.loc[0, f"{name}_class_1_probability"], 1)

    def test_scores_all_four_models_without_claiming_day27_risk(self):
        registry = pretrained_manifest()
        if sklearn.__version__ != registry["runtime_sklearn_version"]:
            message = f"requires scikit-learn {registry['runtime_sklearn_version']}"
            if IN_CI:
                self.fail(message)
            self.skipTest(message)
        result = score_pretrained_models(self.sample_input(), names=("lgb", "lr", "rf", "xgb"))
        self.assertEqual(result["id_student"].tolist(), ["example-001"])
        for name in ("lgb", "lr", "rf", "xgb"):
            col = f"{name}_class_1_probability"
            self.assertIn(col, result)
            self.assertGreaterEqual(result.loc[0, col], 0)
            self.assertLessEqual(result.loc[0, col], 1)
