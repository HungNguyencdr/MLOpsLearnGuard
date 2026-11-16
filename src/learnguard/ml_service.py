"""Model-serving adapter. Training stays on Kaggle.

Loads ``model_pipeline.joblib`` (preprocessing + classifier). If that file is
not in this package directory yet, ``predict_rows`` returns schema-valid mock
predictions so the advisor API and UI keep working.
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
ACCEPTED_MODEL_NAMES = frozenset({"lgb", "lr", "rf", "xgb", "pipeline"})
MOCK_MODEL_VERSION = "notebook-mock-fallback"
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
            "mode": "mock",
            "model_version": MOCK_MODEL_VERSION,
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
    """Load the bundled pipeline, or return None when the artifact is absent."""
    path = artifact_path()
    if not path.is_file():
        return None
    model = joblib.load(path)
    if not hasattr(model, "predict_proba"):
        raise ValueError(
            f"{path.name} must be a classifier pipeline with predict_proba "
            "(preprocessing + model exported from Kaggle)."
        )
    return model


def model_manifest(
    name: str,
    dataset_sha256: str,
    data_manifest: dict | None = None,
    data_manifest_sha256: str | None = None,
) -> dict:
    """Inference-run metadata consumed by ``insert_predictions``.

    ``name`` is accepted for the existing CLI (``lgb``/``lr``/``rf``/``xgb``).
    Every name resolves to the single pipeline artifact.
    """
    if name not in ACCEPTED_MODEL_NAMES:
        raise ValueError(f"unknown model: {name}")
    info = serving_info()
    source = data_manifest or {}
    return {
        "model_version": info["model_version"],
        "model_kind": "pipeline" if info["artifact_present"] else "mock",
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


def predict_rows(frame: pd.DataFrame, model_name: str = "lgb") -> list[RiskPrediction]:
    """Score day-27 snapshots into the existing ``RiskPrediction`` schema."""
    if model_name not in ACCEPTED_MODEL_NAMES:
        raise ValueError(f"unknown model: {model_name}")
    validate_snapshots(frame)
    info = serving_info()
    model = load_pipeline()
    if model is None:
        predictions = [_mock_prediction(row, info) for _, row in frame.iterrows()]
    else:
        predictions = _pipeline_predictions(frame, model, info)
    for prediction in predictions:
        validate_prediction_schema(prediction.to_dict())
    return predictions


def score_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Class-1 probabilities for a feature CSV. Uses the mock scorer if needed."""
    if frame.empty:
        raise ValueError("pretrained input has no rows")
    info = serving_info()
    model = load_pipeline()
    result = pd.DataFrame(index=frame.index)
    for column in ("id_student", "code_module", "code_presentation", "snapshot_id"):
        if column in frame.columns:
            result[column] = frame[column]
    if model is None:
        result["class_1_probability"] = [_mock_probability(row) for _, row in frame.iterrows()]
        result["model_version"] = info["model_version"]
        return result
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
            prediction_id = hashlib.sha256(
                f"{snapshot_id}|{model_version}".encode()
            ).hexdigest()[:24]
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


def _mock_prediction(row: pd.Series, info: dict) -> RiskPrediction:
    snapshot_id = str(row.snapshot_id)
    model_version = info["model_version"]
    key = StudentKey(str(row.id_student), str(row.code_module), str(row.code_presentation))
    prediction_id = hashlib.sha256(f"{snapshot_id}|{model_version}".encode()).hexdigest()[:24]
    if not np.isfinite(_mock_probability(row)):
        return RiskPrediction(
            prediction_id,
            key,
            CUTOFF_DAY,
            "INSUFFICIENT_DATA",
            model_version,
            snapshot_id,
            limitations=["Thiếu feature số trong snapshot."],
            is_demo=True,
        )
    score = _mock_probability(row)
    factors = _mock_factors(row, snapshot_id, model_version)
    return RiskPrediction(
        prediction_id=prediction_id,
        student_key=key,
        cutoff_day=CUTOFF_DAY,
        status="READY",
        model_version=model_version,
        feature_snapshot_id=snapshot_id,
        risk_score=score,
        predicted_label=int(score >= DEFAULT_THRESHOLD),
        threshold=DEFAULT_THRESHOLD,
        risk_factors=factors,
        limitations=[
            "Bản mock: chưa có model_pipeline.joblib. Điểm và SHAP không phải dự báo của model Kaggle.",
        ],
        is_demo=True,
        shap=SHAPMetadata("at_risk", "raw", 0.0, "top_k"),
    )


def _mock_probability(row: pd.Series) -> float:
    clicks = _num(row, "vle_total_clicks")
    days = _num(row, "vle_active_days")
    avg = _num(row, "assess_avg_score")
    late = _num(row, "assess_avg_days_late")
    attempts = _num(row, "num_of_prev_attempts")
    if not all(np.isfinite(value) for value in (clicks, days, avg, late, attempts)):
        return float("nan")
    logit = 1.2 - clicks / 400.0 - days / 12.0 - avg / 80.0 + late / 20.0 + attempts * 0.35
    return float(1.0 / (1.0 + np.exp(-logit)))


def _mock_factors(row: pd.Series, snapshot_id: str, model_version: str) -> list[RiskFactor]:
    signals = {
        "vle_total_clicks": -_num(row, "vle_total_clicks") / 400.0,
        "vle_active_days": -_num(row, "vle_active_days") / 12.0,
        "assess_avg_score": -_num(row, "assess_avg_score") / 80.0,
        "assess_avg_days_late": _num(row, "assess_avg_days_late") / 20.0,
        "num_of_prev_attempts": _num(row, "num_of_prev_attempts") * 0.35,
    }
    ranked = sorted(signals, key=lambda name: abs(signals[name]), reverse=True)[:3]
    factors = []
    for feature in ranked:
        value = row.get(feature, 0)
        if isinstance(value, np.generic):
            value = value.item()
        if pd.isna(value):
            value = "Thiếu dữ liệu"
        factors.append(
            RiskFactor(
                feature=feature,
                observed_value=value,
                shap_value=float(signals[feature]),
                evidence_id=f"{snapshot_id}:{model_version}:{feature}",
                source_refs=[snapshot_id],
            )
        )
    return factors


def _model_feature_names(model) -> list[str]:
    names = getattr(model, "feature_names_in_", None)
    if names is not None:
        return [str(name) for name in list(names)]
    return list(FEATURES)


def _model_inputs(frame: pd.DataFrame, model) -> pd.DataFrame:
    features = _model_feature_names(model)
    working = frame.copy()
    if "assess_cma_avg_score" in features and "assess_cma_avg_score" not in working.columns:
        source = working["assess_avg_score"] if "assess_avg_score" in working else 0.0
        source = working["assess_cma_avg_score"]
    if "assess_avg_score" in features and "assess_avg_score" not in working.columns:
        source = working["assess_cma_avg_score"] if "assess_cma_avg_score" in working else 0.0
        source = working["assess_avg_score"]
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
    except Exception:  # noqa: BLE001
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


def _top_factors(features, contributions, row, snapshot_id: str, model_version: str) -> list[RiskFactor]:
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


def _num(row: pd.Series, name: str) -> float:
    if name not in row.index:
        return 0.0
    value = pd.to_numeric(row[name], errors="coerce")
    if pd.isna(value):
        return 0.0
    return float(value)
