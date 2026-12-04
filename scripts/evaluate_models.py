"""Benchmark the four Kaggle-exported pipelines on the shared Golden Test Set.

Read-only with respect to model artifacts and the production model: this script
loads ``joblib/*_pipeline.joblib`` and ``tests/fixtures/golden_test.csv`` and
writes only into ``reports/model_evaluation/``. It never trains, tunes or
re-serialises a model, and never re-splits the data.

Usage::

    .venv312/bin/python scripts/evaluate_models.py

Provenance of the decision thresholds
-------------------------------------
The notebook exports thresholds inside ``model_benchmark_manifest.json``
(section VIII, cell 19). That file was not shipped with the downloaded
artifacts, so the thresholds used here are the values recorded verbatim in the
version-32 notebook execution output of the same cell group (cell 13 benchmark
table, printed to 6 decimals on the internal 2013 validation split). They are
*not* re-optimised here: the Golden Test Set is never used to pick a threshold.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT / "joblib"
GOLDEN_PATH = ROOT / "tests" / "fixtures" / "golden_test.csv"
REPORTS_DIR = ROOT / "reports" / "model_evaluation"
PRODUCTION_ARTIFACT = ROOT / "src" / "learnguard" / "model_pipeline.joblib"

TARGET_COLUMN = "target"
POSITIVE_CLASS = 1  # 1 = at-risk (Fail / Withdrawn), 0 = Pass / Distinction

# ``model_benchmark_manifest.json`` (Kaggle output of notebook v32) is absent
# from the shipped bundle. These are the recorded values of the same export
# cell, in notebook order. ``sha256_prefix`` is the 12-hex prefix the notebook
# printed next to each artifact.
NOTEBOOK_RECORDED = {
    "Logistic Regression": {
        "file": "lr_pipeline.joblib",
        "sha256_prefix": "fdc5fabe2537",
        "optimal_threshold": 0.459909,
    },
    "Random Forest": {
        "file": "rf_pipeline.joblib",
        "sha256_prefix": "d1cf3538baa6",
        "optimal_threshold": 0.354556,
    },
    "XGBoost": {
        "file": "xgb_pipeline.joblib",
        "sha256_prefix": "2b68a3326aaf",
        "optimal_threshold": 0.387698,
    },
    "LightGBM": {
        "file": "lgb_pipeline.joblib",
        "sha256_prefix": "737c7b4aa60a",
        "optimal_threshold": 0.393305,
    },
}

# Notebook cell 13: Temporal Test 2014 (15,735 rows), manifest thresholds.
NOTEBOOK_TEMPORAL_2014 = {
    "Logistic Regression": {"pr_auc": 0.663592, "roc_auc": 0.716457, "recall": 0.739451,
                            "precision": 0.574427, "f1": 0.646576, "alert_rate": 0.566126},
    "Random Forest": {"pr_auc": 0.703617, "roc_auc": 0.744601, "recall": 0.900578,
                      "precision": 0.516621, "f1": 0.656587, "alert_rate": 0.766635},
    "XGBoost": {"pr_auc": 0.709697, "roc_auc": 0.748422, "recall": 0.823555,
                "precision": 0.557796, "f1": 0.665111, "alert_rate": 0.649317},
    "LightGBM": {"pr_auc": 0.707931, "roc_auc": 0.748081, "recall": 0.833382,
                 "precision": 0.558493, "f1": 0.668793, "alert_rate": 0.656244},
}

# Notebook cell 19: scores the notebook recorded for the production (LightGBM)
# pipeline on this very 1,000-row file.
NOTEBOOK_GOLDEN_LIGHTGBM = {"pr_auc": 0.7128, "roc_auc": 0.7600, "recall": 0.8386}

TABLE_ORDER = ["Logistic Regression", "Random Forest", "XGBoost", "LightGBM"]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def dependency_versions() -> dict[str, str]:
    import lightgbm
    import scipy
    import sklearn
    import xgboost

    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "scikit-learn": sklearn.__version__,
        "xgboost": xgboost.__version__,
        "lightgbm": lightgbm.__version__,
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "joblib": joblib.__version__,
    }


def inspect_artifact(
    name: str, spec: dict, expected_features: list[str], expected_order: list[str]
) -> tuple[object | None, dict]:
    """Load one artifact and record integrity + compatibility facts."""
    path = MODELS_DIR / spec["file"]
    record: dict = {
        "model": name,
        "file": spec["file"],
        "path": str(path.relative_to(ROOT)),
        "exists": path.is_file(),
        "sha256": None,
        "notebook_recorded_sha256_prefix": spec["sha256_prefix"],
        "notebook_prefix_matches": None,
        "manifest_threshold": spec["optimal_threshold"],
        "loaded": False,
        "error": None,
        "is_sklearn_pipeline": False,
        "pipeline_steps": None,
        "classifier_class": None,
        "classifier_params": None,
        "has_predict_proba": False,
        "classes": None,
        "n_features_in": None,
        "feature_set_matches_contract": None,
        "feature_order_matches_golden_order": None,
        "feature_order_matches_contract": None,
        "preprocessor_steps": None,
        "transformed_width": None,
        "categorical_columns": None,
        "numeric_column_count": None,
        "predict_proba_ok": False,
    }
    if not path.is_file():
        record["error"] = "artifact file missing"
        return None, record

    digest = sha256_file(path)
    record["sha256"] = digest
    record["notebook_prefix_matches"] = digest.startswith(spec["sha256_prefix"])

    try:
        model = joblib.load(path)
    except Exception as exc:  # noqa: BLE001 - report, never patch the artifact
        record["error"] = f"{type(exc).__name__}: {exc}"
        return None, record

    record["loaded"] = True
    steps = getattr(model, "named_steps", None)
    record["is_sklearn_pipeline"] = steps is not None and bool(steps)
    record["pipeline_steps"] = list(steps) if steps is not None else None
    record["has_predict_proba"] = hasattr(model, "predict_proba")
    record["n_features_in"] = int(getattr(model, "n_features_in_", 0)) or None

    if steps:
        classifier = steps.get("classifier")
        if classifier is not None:
            record["classifier_class"] = type(classifier).__name__
            params = classifier.get_params()
            record["classifier_params"] = {
                key: (value.item() if isinstance(value, np.generic) else value)
                for key, value in params.items()
                if key
                in {
                    "C",
                    "solver",
                    "penalty",
                    "class_weight",
                    "scale_pos_weight",
                    "n_estimators",
                    "max_depth",
                    "learning_rate",
                    "num_leaves",
                    "min_child_samples",
                    "min_samples_leaf",
                    "max_features",
                    "subsample",
                    "colsample_bytree",
                    "random_state",
                }
            }
            classes = getattr(classifier, "classes_", None)
            record["classes"] = [int(item) for item in classes] if classes is not None else None

        preprocessor = steps.get("preprocessor")
        if preprocessor is not None and hasattr(preprocessor, "transformers"):
            record["preprocessor_steps"] = [
                (transform_name, type(transformer).__name__, list(columns))
                for transform_name, transformer, columns in preprocessor.transformers
            ]
            try:
                record["transformed_width"] = len(preprocessor.get_feature_names_out())
            except Exception:  # noqa: BLE001 - informational only
                record["transformed_width"] = None
            for transform_name, _transformer, columns in preprocessor.transformers:
                if transform_name == "cat":
                    record["categorical_columns"] = list(columns)
                if transform_name == "num":
                    record["numeric_column_count"] = len(columns)

    names = getattr(model, "feature_names_in_", None)
    if names is not None:
        names = [str(item) for item in list(names)]
        record["feature_order_matches_golden_order"] = names == list(expected_order)
        record["feature_order_matches_contract"] = names == list(expected_features)
        record["feature_set_matches_contract"] = set(names) == set(expected_features)
    return model, record


def model_inputs(frame: pd.DataFrame, model) -> pd.DataFrame:
    """Raw features in the model's own training order; ``target`` never enters."""
    names = [str(item) for item in list(getattr(model, "feature_names_in_", []))]
    if not names:
        names = [column for column in frame.columns if column != TARGET_COLUMN]
    return frame.loc[:, names].copy()


def evaluate(y_true: np.ndarray, y_prob: np.ndarray, threshold: float) -> dict:
    """Classic metrics; undefined values are reported as ``None``, never invented."""
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob, dtype=float)
    y_pred = (y_prob >= threshold).astype(int)

    tp = int(((y_pred == 1) & (y_true == 1)).sum())
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    fn = int(((y_pred == 0) & (y_true == 1)).sum())
    tn = int(((y_pred == 0) & (y_true == 0)).sum())

    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and (precision + recall)
        else None
    )
    accuracy = (tp + tn) / len(y_true) if len(y_true) else None
    fpr = fp / (fp + tn) if (fp + tn) else None
    alert_rate = (tp + fp) / len(y_true) if len(y_true) else None

    single_class = len(np.unique(y_true)) < 2
    return {
        "n_samples": int(len(y_true)),
        "threshold": float(threshold),
        "pr_auc": None if single_class else float(average_precision_score(y_true, y_prob)),
        "roc_auc": None if single_class else float(roc_auc_score(y_true, y_prob)),
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "alert_rate": alert_rate,
        "false_positive_rate": fpr,
    }


def write_confusion_matrices(results: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import ConfusionMatrixDisplay, confusion_matrix

    figure, axes = plt.subplots(2, 2, figsize=(11, 9))
    for axis, name in zip(axes.flat, TABLE_ORDER):
        result = results[name]
        matrix = confusion_matrix(
            result["y_true"], result["y_pred"], labels=[0, 1]
        )
        display = ConfusionMatrixDisplay(
            confusion_matrix=matrix, display_labels=["Not at risk (0)", "At risk (1)"]
        )
        display.plot(ax=axis, cmap="Blues", colorbar=False, values_format="d")
        axis.set_title(f"{name}\nthreshold = {result['threshold']:.4f}", fontweight="bold")
        axis.grid(False)
    figure.suptitle(
        "Confusion matrices on the shared Golden Test Set (n=1,000)",
        fontsize=13,
        fontweight="bold",
        y=0.99,
    )
    figure.tight_layout()
    figure.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def write_curves(results: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import PrecisionRecallDisplay, RocCurveDisplay

    figure, (pr_axis, roc_axis) = plt.subplots(1, 2, figsize=(13.5, 5.5))
    for name in TABLE_ORDER:
        result = results[name]
        PrecisionRecallDisplay.from_predictions(
            result["y_true"], result["y_prob"], name=name, ax=pr_axis
        )
        RocCurveDisplay.from_predictions(
            result["y_true"], result["y_prob"], name=name, ax=roc_axis
        )
        pr_axis.plot(
            result["recall"],
            result["precision"],
            marker="o",
            markersize=7,
            linestyle="none",
            label=f"{name} operating point",
        )
    pr_axis.set_title("Precision-Recall (Golden Test Set, n=1,000)", fontweight="bold")
    roc_axis.set_title("ROC (Golden Test Set, n=1,000)", fontweight="bold")
    pr_axis.legend(loc="lower left", fontsize=8)
    roc_axis.legend(loc="lower right", fontsize=8)
    figure.tight_layout()
    figure.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def markdown_table(rows: list[dict]) -> str:
    def fmt(value, digits=4):
        return "undefined" if value is None else f"{value:.{digits}f}"

    header = (
        "| Model | Threshold | PR-AUC | ROC-AUC | Accuracy | Precision | Recall | F1 | "
        "Alert Rate |"
    )
    separator = "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
    lines = [header, separator]
    for row in rows:
        lines.append(
            f"| {row['model']} | {row['threshold']:.4f} | {fmt(row['pr_auc'])} | "
            f"{fmt(row['roc_auc'])} | {fmt(row['accuracy'])} | {fmt(row['precision'])} | "
            f"{fmt(row['recall'])} | {fmt(row['f1'])} | {fmt(row['alert_rate'])} |"
        )
    return "\n".join(lines)


def main() -> int:
    sys.path.insert(0, str(ROOT / "src"))
    from learnguard.contracts import FEATURES

    if not GOLDEN_PATH.is_file():
        print(f"MISSING golden test set: {GOLDEN_PATH}", file=sys.stderr)
        return 2

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    golden = pd.read_csv(GOLDEN_PATH)
    if TARGET_COLUMN not in golden.columns:
        print(f"MISSING '{TARGET_COLUMN}' column in {GOLDEN_PATH}", file=sys.stderr)
        return 2

    manifest_paths = [
        MODELS_DIR / "model_benchmark_manifest.json",
        ROOT / "artifacts" / "models" / "model_benchmark_manifest.json",
    ]
    manifest_found = next((path for path in manifest_paths if path.is_file()), None)

    deps = dependency_versions()
    integrity_models: dict[str, dict] = {}
    results: dict[str, dict] = {}
    loads: dict[str, object] = {}

    y_true = golden[TARGET_COLUMN].to_numpy().astype(int)
    golden_features = [column for column in golden.columns if column != TARGET_COLUMN]

    for name in TABLE_ORDER:
        spec = NOTEBOOK_RECORDED[name]
        model, record = inspect_artifact(name, spec, list(FEATURES), golden_features)
        integrity_models[name] = record
        if model is None:
            continue
        loads[name] = model
        inputs = model_inputs(golden, model)
        probabilities = np.asarray(model.predict_proba(inputs), dtype=float)[:, 1]
        threshold = float(spec["optimal_threshold"])
        metrics = evaluate(y_true, probabilities, threshold)
        metrics.update(
            model=name,
            file=spec["file"],
            y_true=y_true,
            y_prob=probabilities,
            y_pred=(probabilities >= threshold).astype(int),
        )
        record["predict_proba_ok"] = True
        record["probability_summary"] = {
            "min": float(np.min(probabilities)),
            "max": float(np.max(probabilities)),
            "mean": float(np.mean(probabilities)),
            "all_finite": bool(np.isfinite(probabilities).all()),
            "within_unit_interval": bool(
                np.all((probabilities >= 0.0) & (probabilities <= 1.0))
            ),
        }
        results[name] = metrics

    reference_order = (
        [str(item) for item in list(loads[TABLE_ORDER[0]].feature_names_in_)]
        if TABLE_ORDER[0] in loads
        else []
    )
    observations = {
        # Informational only: artefacts keep the notebook column order. This would matter
        # solely for a caller passing a positionally ordered matrix instead of a named frame.
        "artifact_order_equals_contract_order": all(
            record["feature_order_matches_contract"] for record in integrity_models.values()
        ),
        "positional_differences_vs_contract_order": [
            {"position": position, "contract": contract_name, "artifact": artifact_name}
            for position, (contract_name, artifact_name) in enumerate(
                zip(FEATURES, reference_order)
            )
            if contract_name != artifact_name
        ],
    }

    integrity = {
        "notebook": "ouladdataminer",
        "notebook_version": 32,
        "notebook_section": "VIII. Export Model Artifacts, Manifest & Golden Test Set",
        "evaluated_at_utc": pd.Timestamp.utcnow().isoformat(),
        "serialization_environment_expected": {"scikit-learn": "1.6.1"},
        "runtime_environment": deps,
        "golden_test": {
            "path": str(GOLDEN_PATH.relative_to(ROOT)),
            "sha256": sha256_file(GOLDEN_PATH),
            "rows": int(len(golden)),
            "feature_columns": int(len(golden.columns) - 1),
            "target_column": TARGET_COLUMN,
            "positive_class": POSITIVE_CLASS,
            "positive_rate": float(y_true.mean()),
            "has_sample_identifier": False,
        },
        "manifest": {
            "expected_filename": "model_benchmark_manifest.json",
            "found": manifest_found is not None,
            "searched_paths": [str(path.relative_to(ROOT)) for path in manifest_paths],
            "threshold_source": (
                "model_benchmark_manifest.json"
                if manifest_found is not None
                else "notebook v32 export-cell output (cell 13 benchmark table, 6 decimals)"
            ),
            "note": (
                "Manifest file absent from the shipped bundle; thresholds and digest prefixes "
                "were taken verbatim from the v32 notebook execution output of the same export "
                "cell. No threshold was optimised on the Golden Test Set."
            ),
        },
        "production_artifact": {
            "path": str(PRODUCTION_ARTIFACT.relative_to(ROOT)),
            "sha256": sha256_file(PRODUCTION_ARTIFACT) if PRODUCTION_ARTIFACT.is_file() else None,
            "matches_lgb_candidate": (
                PRODUCTION_ARTIFACT.is_file()
                and sha256_file(PRODUCTION_ARTIFACT)
                == (integrity_models.get("LightGBM") or {}).get("sha256")
            ),
            "note": "Read-only check: the served artifact is not modified by this evaluation.",
        },
        "models": integrity_models,
        "checks": {
            "all_artifacts_present": all(
                record["exists"] for record in integrity_models.values()
            ),
            "all_digest_prefixes_match_notebook": all(
                record["notebook_prefix_matches"] for record in integrity_models.values()
            ),
            "all_loaded": all(record["loaded"] for record in integrity_models.values()),
            "all_are_pipelines": all(
                record["is_sklearn_pipeline"] for record in integrity_models.values()
            ),
            "all_have_predict_proba": all(
                record["has_predict_proba"] for record in integrity_models.values()
            ),
            "all_feature_sets_match_contract": all(
                record["feature_set_matches_contract"] for record in integrity_models.values()
            ),
            "all_feature_orders_match_golden_column_order": all(
                record["feature_order_matches_golden_order"]
                for record in integrity_models.values()
            ),
        },
        "observations": observations,
    }
    (REPORTS_DIR / "artifact_integrity.json").write_text(
        json.dumps(integrity, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    prediction_frame = pd.DataFrame({"sample_id": np.arange(len(golden)), "target": y_true})
    for name in TABLE_ORDER:
        if name not in results:
            continue
        slug = name.lower().replace(" ", "_")
        prediction_frame[f"prob_{slug}"] = results[name]["y_prob"]
    for name in TABLE_ORDER:
        if name not in results:
            continue
        slug = name.lower().replace(" ", "_")
        prediction_frame[f"pred_{slug}"] = results[name]["y_pred"]
        prediction_frame[f"threshold_{slug}"] = results[name]["threshold"]
    prediction_frame.to_csv(REPORTS_DIR / "golden_test_predictions.csv", index=False)

    rows = []
    for name in TABLE_ORDER:
        if name not in results:
            continue
        result = results[name]
        rows.append(
            {
                "model": name,
                "artifact": NOTEBOOK_RECORDED[name]["file"],
                "threshold": result["threshold"],
                "threshold_source": integrity["manifest"]["threshold_source"],
                "n_samples": result["n_samples"],
                "pr_auc": result["pr_auc"],
                "roc_auc": result["roc_auc"],
                "accuracy": result["accuracy"],
                "precision": result["precision"],
                "recall": result["recall"],
                "f1": result["f1"],
                "tn": result["tn"],
                "fp": result["fp"],
                "fn": result["fn"],
                "tp": result["tp"],
                "alert_rate": result["alert_rate"],
                "false_positive_rate": result["false_positive_rate"],
            }
        )
    benchmark = pd.DataFrame(rows)
    benchmark.to_csv(REPORTS_DIR / "benchmark_results.csv", index=False)

    if results:
        write_confusion_matrices(results, REPORTS_DIR / "confusion_matrices.png")
        write_curves(results, REPORTS_DIR / "pr_roc_curves.png")

    print(f"Golden test: {GOLDEN_PATH.relative_to(ROOT)} ({len(golden)} rows, "
          f"positive rate {y_true.mean():.4f})")
    print(f"Manifest found: {manifest_found is not None}")
    print()
    print(markdown_table(
        [
            {
                "model": name,
                "threshold": results[name]["threshold"],
                **{key: results[name][key] for key in
                   ("pr_auc", "roc_auc", "accuracy", "precision", "recall", "f1", "alert_rate")},
            }
            for name in TABLE_ORDER
            if name in results
        ]
    ))
    print()

    reference = NOTEBOOK_GOLDEN_LIGHTGBM
    if "LightGBM" in results:
        light = results["LightGBM"]
        print(
            "LightGBM vs notebook-recorded Golden Test scores: "
            f"PR-AUC {light['pr_auc']:.4f} vs {reference['pr_auc']:.4f}; "
            f"ROC-AUC {light['roc_auc']:.4f} vs {reference['roc_auc']:.4f}; "
            f"Recall {light['recall']:.4f} vs {reference['recall']:.4f}"
        )

    print()
    print("Model | Golden PR-AUC | Notebook Temporal-2014 PR-AUC | delta")
    for name in TABLE_ORDER:
        if name not in results:
            continue
        golden_pr = results[name]["pr_auc"]
        reference_pr = NOTEBOOK_TEMPORAL_2014[name]["pr_auc"]
        delta = "undefined" if golden_pr is None else f"{golden_pr - reference_pr:+.4f}"
        print(f"{name} | {golden_pr:.4f} | {reference_pr:.4f} | {delta}")

    print()
    print("Wrote:", ", ".join(sorted(path.name for path in REPORTS_DIR.iterdir())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
