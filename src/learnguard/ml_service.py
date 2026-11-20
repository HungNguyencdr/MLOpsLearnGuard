"""Model-serving adapter. Training stays on Kaggle.

Loads the single ``model_pipeline.joblib`` artifact (preprocessing + classifier).
Inference fails if the artifact is missing; demo records are created by ``seed-demo``.
"""

from __future__ import annotations

import hashlib
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    STATIC_FEATURES,
    RiskFactor,
    RiskPrediction,
    SHAPMetadata,
    StudentKey,
    validate_prediction_schema,
)

PACKAGE_DIR = Path(__file__).resolve().parent
ARTIFACT_NAME = "model_pipeline.joblib"
DEFAULT_THRESHOLD = 0.4004
_NUMERIC_SKIP = set(STATIC_FEATURES[:5] + ("disability",))


def artifact_path() -> Path:
    """Location expected for the Kaggle-exported pipeline."""
    return PACKAGE_DIR / ARTIFACT_NAME


def serving_info() -> dict:
    """Describe the active artifact without requiring a successful prediction."""
    path = artifact_path()
    if not path.is_file():
        return {
            "artifact": ARTIFACT_NAME,
            "artifact_present": False,
            "mode": "unavailable",
            "model_version": None,
            "artifact_sha256": None,
            "threshold": DEFAULT_THRESHOLD,
            "feature_schema": FEATURE_SCHEMA_VERSION,
            "features": list(FEATURES),
        }
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "artifact": str(path.name),
        "artifact_present": True,
        "mode": "pipeline",
        "model_version": f"notebook-pipeline-{digest[:12]}",
        "artifact_sha256": digest,
        "threshold": DEFAULT_THRESHOLD,
        "feature_schema": FEATURE_SCHEMA_VERSION,
        "features": list(FEATURES),
    }


def load_pipeline():
    """Load the bundled pipeline or fail before producing any scores."""
    path = artifact_path()
    if not path.is_file():
        raise FileNotFoundError(f"model artifact missing: {path}; run cannot produce predictions")
    model = joblib.load(path)
    if not hasattr(model, "predict_proba"):
        raise ValueError(
            f"{path.name} must be a classifier pipeline with predict_proba "
            "(preprocessing + model exported from Kaggle)."
        )
    return model


def model_manifest(
    dataset_sha256: str,
    data_manifest: dict | None = None,
    data_manifest_sha256: str | None = None,
) -> dict:
    """Inference-run metadata for the single packaged pipeline artifact."""
    info = serving_info()
    if not info["artifact_present"]:
        raise FileNotFoundError(f"model artifact missing: {artifact_path()}")
    source = data_manifest or {}
    return {
        "model_version": info["model_version"],
        "model_kind": "pipeline",
        "artifact": info["artifact"],
        "artifact_sha256": info["artifact_sha256"],
        "dataset_sha256": dataset_sha256,
        "inference_dataset_sha256": dataset_sha256,
        "dataset_sha256_semantics": "SHA-256 of the feature snapshot CSV used for this inference run",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": list(FEATURES),
        "cutoff_day": CUTOFF_DAY,
        "threshold": info["threshold"],
        "source_dataset_version": source.get("source_dataset_version"),
        "source_dataset_sha256": source.get("source_dataset_sha256")
        or source.get("source_fingerprint"),
        "source_imported_at": source.get("source_imported_at"),
        "source_storage": source.get("source_storage"),
        "source_content_verified": source.get("source_content_verified", False),
        "source_fingerprint": source.get("source_fingerprint"),
        "data_manifest_sha256": data_manifest_sha256,
        "source_manifest_verified": data_manifest is not None,
        "raw_source_files": source.get("files", {}),
    }


def validate_snapshots(frame: pd.DataFrame, with_target: bool = False) -> None:
    required = {
        "id_student",
        "code_module",
        "code_presentation",
        "snapshot_id",
        "cutoff_day",
        "schema_version",
        *FEATURES,
    }
    allowed = required | {"target", "assess_cma_avg_score"}
    missing = required - set(frame.columns)
    if missing == {"assess_avg_score"} and "assess_cma_avg_score" in frame.columns:
        missing = set()
    if missing:
        raise ValueError(f"snapshot missing {sorted(missing)}")
    if set(frame.columns) - allowed:
        raise ValueError(f"unapproved snapshot fields: {sorted(set(frame.columns) - allowed)}")
    if (frame.cutoff_day != CUTOFF_DAY).any() or (
        frame.schema_version != FEATURE_SCHEMA_VERSION
    ).any():
        raise ValueError("cutoff/schema mismatch")
    if frame.duplicated(["id_student", "code_module", "code_presentation"]).any():
        raise ValueError("duplicate prediction unit")
    if with_target and not frame.target.isin([0, 1]).all():
        raise ValueError("target must be binary")
    if frame.empty:
        raise ValueError("snapshot has no rows")


def predict_rows(frame: pd.DataFrame) -> list[RiskPrediction]:
    """Score day-27 snapshots into the existing ``RiskPrediction`` schema."""
    validate_snapshots(frame)
    info = serving_info()
    model = load_pipeline()
    predictions = _pipeline_predictions(frame, model, info)
    for prediction in predictions:
        validate_prediction_schema(prediction.to_dict())
    return predictions


def score_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Class-1 probabilities from the packaged pipeline for a feature CSV."""
    if frame.empty:
        raise ValueError("pretrained input has no rows")
    info = serving_info()
    model = load_pipeline()
    result = pd.DataFrame(index=frame.index)
    for column in ("id_student", "code_module", "code_presentation", "snapshot_id"):
        if column in frame.columns:
            result[column] = frame[column]
    inputs = _model_inputs(frame, model)
    scores = np.asarray(model.predict_proba(inputs), dtype=float)[:, 1]
    result["class_1_probability"] = scores
    result["model_version"] = info["model_version"]
    return result


def _pipeline_predictions(frame: pd.DataFrame, model, info: dict) -> list[RiskPrediction]:
    model_features = _model_feature_names(model)
    threshold = float(info["threshold"])
    model_version = info["model_version"]
    groups = _feature_groups(model, model_features)
    explainer = _explainer(model)
    shap_metadata = SHAPMetadata(
        explained_class="at_risk",
        output_space="raw",
        base_value=_base_value(explainer) if explainer is not None else 0.0,
        contribution_scope="top_k",
    )
    predictions: list[RiskPrediction] = []
    for start in range(0, len(frame), 512):
        part = frame.iloc[start : start + 512]
        inputs = _model_inputs(part, model)
        invalid = _invalid_numeric_mask(inputs, model_features)
        scores = np.full(len(part), np.nan)
        contributions = np.zeros((len(part), len(model_features)))
        if (~invalid).any():
            valid_inputs = inputs.loc[~invalid]
            scores[~invalid.to_numpy()] = model.predict_proba(valid_inputs)[:, 1]
            if explainer is not None and groups is not None:
                contributions[~invalid.to_numpy()] = _contributions(
                    model, valid_inputs, groups, explainer
                )
        for index, (_, row) in enumerate(part.iterrows()):
            snapshot_id = str(row.snapshot_id)
            key = StudentKey(str(row.id_student), str(row.code_module), str(row.code_presentation))
            prediction_id = hashlib.sha256(f"{snapshot_id}|{model_version}".encode()).hexdigest()[
                :24
            ]
            if invalid.iloc[index]:
                predictions.append(
                    RiskPrediction(
                        prediction_id,
                        key,
                        CUTOFF_DAY,
                        "INSUFFICIENT_DATA",
                        model_version,
                        snapshot_id,
                        limitations=["Thiếu feature số trong snapshot."],
                    )
                )
                continue
            factors = _top_factors(
                model_features,
                contributions[index],
                inputs.iloc[index],
                snapshot_id,
                model_version,
            )
            score = float(scores[index])
            predictions.append(
                RiskPrediction(
                    prediction_id=prediction_id,
                    student_key=key,
                    cutoff_day=CUTOFF_DAY,
                    status="READY",
                    model_version=model_version,
                    feature_snapshot_id=snapshot_id,
                    risk_score=score,
                    predicted_label=int(score >= threshold),
                    threshold=threshold,
                    risk_factors=factors,
                    limitations=[
                        "SHAP mô tả đóng góp của model, không chứng minh nguyên nhân.",
                    ],
                    shap=shap_metadata,
                )
            )
    return predictions


def _model_feature_names(model) -> list[str]:
    names = getattr(model, "feature_names_in_", None)
    if names is not None:
        return [str(name) for name in list(names)]
    return list(FEATURES)


def _model_inputs(frame: pd.DataFrame, model) -> pd.DataFrame:
    features = _model_feature_names(model)
    working = frame.copy()
    if "assess_cma_avg_score" in features and "assess_cma_avg_score" not in working.columns:
        source = working.get("assess_avg_score", 0.0)
        working["assess_cma_avg_score"] = source
    if "assess_avg_score" in features and "assess_avg_score" not in working.columns:
        source = working.get("assess_cma_avg_score", 0.0)
        working["assess_avg_score"] = source
    missing = [name for name in features if name not in working.columns]
    if missing:
        raise ValueError(f"snapshot missing model features: {missing}")
    return working.loc[:, features].copy()


def _invalid_numeric_mask(inputs: pd.DataFrame, model_features: list[str]) -> pd.Series:
    numeric = [
        name for name in model_features if name not in _NUMERIC_SKIP and name in inputs.columns
    ]
    if not numeric:
        return pd.Series(False, index=inputs.index)
    values = inputs[numeric].apply(pd.to_numeric, errors="coerce")
    return pd.Series(np.isinf(values.to_numpy(dtype=float)).any(axis=1), index=inputs.index)


def _feature_groups(model, model_features: list[str]) -> list[list[int]] | None:
    steps = getattr(model, "named_steps", None)
    preprocessor = steps.get("preprocessor") if steps is not None else None
    if preprocessor is None or not hasattr(preprocessor, "get_feature_names_out"):
        return None
    names = list(preprocessor.get_feature_names_out())
    groups = []
    for feature in model_features:
        groups.append(
            [
                index
                for index, name in enumerate(names)
                if name == f"num__{feature}" or name.startswith(f"cat__{feature}_")
            ]
        )
    if any(not columns for columns in groups):
        return None
    return groups


def _explainer(model):
    import shap

    steps = getattr(model, "named_steps", None)
    classifier = steps["classifier"] if steps is not None and "classifier" in steps else model
    try:
        if hasattr(classifier, "get_booster"):
            booster = classifier.get_booster()
            orig_save_raw = booster.save_raw

            def patched_save_raw(*args, **kwargs):
                return orig_save_raw(*args, **kwargs).replace(b"[5E-1]", b" 5E-1 ")

            booster.save_raw = patched_save_raw
        if (
            hasattr(classifier, "booster_")
            or hasattr(classifier, "estimators_")
            or hasattr(classifier, "get_booster")
        ):
            return shap.TreeExplainer(classifier)
        preprocessor = steps.get("preprocessor") if steps is not None else None
        if preprocessor is None or not hasattr(preprocessor, "get_feature_names_out"):
            return None
        width = len(preprocessor.get_feature_names_out())
        return shap.LinearExplainer(classifier, np.zeros((1, width)))
    except (ValueError, TypeError, AttributeError, RuntimeError):
        return None


def _contributions(model, inputs: pd.DataFrame, groups: list[list[int]], explainer) -> np.ndarray:
    transformed = model.named_steps["preprocessor"].transform(inputs)
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore", message="LightGBM binary classifier with TreeExplainer shap values output*"
        )
        values = explainer.shap_values(transformed)
    if isinstance(values, list):
        values = values[-1]
    values = np.asarray(values)
    if values.ndim == 3:
        values = values[:, :, -1]
    return np.column_stack([values[:, positions].sum(axis=1) for positions in groups])


def _base_value(explainer) -> float:
    values = np.asarray(explainer.expected_value, dtype=float).reshape(-1)
    if not values.size:
        return 0.0
    return float(values[-1])


def _top_factors(
    features, contributions, row, snapshot_id: str, model_version: str
) -> list[RiskFactor]:
    order = np.argsort(-np.abs(contributions))
    factors = []
    for position in order:
        feature = features[position]
        if feature not in FEATURES:
            continue
        value = row[feature]
        if isinstance(value, np.generic):
            value = value.item()
        if pd.isna(value):
            value = "Thiếu dữ liệu"
        factors.append(
            RiskFactor(
                feature=feature,
                observed_value=value,
                shap_value=float(contributions[position]),
                evidence_id=f"{snapshot_id}:{model_version}:{feature}",
                source_refs=[snapshot_id],
            )
        )
        if len(factors) == 3:
            break
    return factors
