"""Batch inference with the notebook's packaged LightGBM or LR pipeline."""

from __future__ import annotations

import hashlib
import warnings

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
from .pretrained import load_pretrained_model, pretrained_manifest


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


def model_manifest(
    name: str,
    dataset_sha256: str,
    data_manifest: dict | None = None,
    data_manifest_sha256: str | None = None,
) -> dict:
    """Describe an inference run: artifact, snapshot CSV and source dataset.

    ``dataset_sha256`` is the checksum of the feature CSV used for inference.
    The source OULAD dataset (hash, version, import time) comes from the data
    manifest written by ``prepare`` when it is available and verified.
    """
    registry = pretrained_manifest()
    if name not in registry["models"]:
        raise ValueError(f"unknown model: {name}")
    entry = registry["models"][name]
    source = data_manifest or {}
    return {
        "model_version": f"notebook-{name}-{entry['sha256'][:12]}",
        "model_kind": name,
        "artifact": entry["file"],
        "artifact_sha256": entry["sha256"],
        "dataset_sha256": dataset_sha256,
        "inference_dataset_sha256": dataset_sha256,
        "dataset_sha256_semantics": "SHA-256 of the feature snapshot CSV used for this inference run",
        "training_dataset_sha256": registry.get("training_dataset_sha256"),
        "source_notebook": registry.get("source_notebook"),
        "source_notebook_sha256": registry.get("source_notebook_sha256"),
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": list(FEATURES),
        "cutoff_day": CUTOFF_DAY,
        "threshold": registry["thresholds"][name],
        "threshold_source": registry.get("threshold_source"),
        "assessment_score_availability_verified": registry.get(
            "assessment_score_availability_verified", False
        ),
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
        "notebook": "scripts/ouladdataminer.ipynb",
    }


def _feature_columns(model) -> list[list[int]]:
    names = model.named_steps["preprocessor"].get_feature_names_out()
    model_in = getattr(model, "feature_names_in_", None)
    features = list(model_in) if model_in is not None else list(FEATURES)
    groups = []
    for feature in features:
        groups.append(
            [
                index
                for index, name in enumerate(names)
                if name == f"num__{feature}" or name.startswith(f"cat__{feature}_")
            ]
        )
    if any(not columns for columns in groups):
        raise ValueError("model transformer output cannot be mapped to input features")
    return groups


def _explainer(model, transformed_width: int):
    import shap

    classifier = model.named_steps["classifier"]
    if (
        hasattr(classifier, "booster_")
        or hasattr(classifier, "estimators_")
        or hasattr(classifier, "get_booster")
    ):
        if hasattr(classifier, "get_booster"):
            booster = classifier.get_booster()
            orig_save_raw = booster.save_raw

            def patched_save_raw(*args, **kwargs):
                raw = orig_save_raw(*args, **kwargs)
                return raw.replace(b"[5E-1]", b" 5E-1 ")

            booster.save_raw = patched_save_raw
        return shap.TreeExplainer(classifier)
    return shap.LinearExplainer(classifier, np.zeros((1, transformed_width)))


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
    if values.shape != transformed.shape:
        raise ValueError("SHAP output shape mismatch")
    return np.column_stack([values[:, positions].sum(axis=1) for positions in groups])


def _base_value(explainer) -> float:
    values = np.asarray(explainer.expected_value, dtype=float).reshape(-1)
    if not values.size:
        raise ValueError("SHAP explainer has no base value")
    return float(values[-1])


def predict_rows(frame: pd.DataFrame, model_name: str = "lgb") -> list[RiskPrediction]:
    validate_snapshots(frame)
    model = load_pretrained_model(model_name)
    registry = pretrained_manifest()
    entry = registry["models"][model_name]
    raw_features = entry.get("features")
    if raw_features is None:
        model_in = getattr(model, "feature_names_in_", None)
        model_features = list(model_in) if model_in is not None else list(FEATURES)
    else:
        model_features = list(raw_features)
    threshold = float(registry["thresholds"][model_name])
    model_version = f"notebook-{model_name}-{registry['models'][model_name]['sha256'][:12]}"
    groups = _feature_columns(model)
    explainer = _explainer(model, len(model.named_steps["preprocessor"].get_feature_names_out()))
    shap_metadata = SHAPMetadata(
        explained_class="at_risk",
        output_space="raw",
        base_value=_base_value(explainer),
        contribution_scope="top_k",
    )
    predictions = []
    for start in range(0, len(frame), 512):
        part = frame.iloc[start : start + 512]
        part_inputs = part.copy()
        if (
            "assess_cma_avg_score" in model_features
            and "assess_cma_avg_score" not in part_inputs.columns
        ):
            if "assess_avg_score" in part_inputs.columns:
                part_inputs["assess_cma_avg_score"] = part_inputs["assess_avg_score"]
            else:
                part_inputs["assess_cma_avg_score"] = 0.0
        if "assess_avg_score" in model_features and "assess_avg_score" not in part_inputs.columns:
            if "assess_cma_avg_score" in part_inputs.columns:
                part_inputs["assess_avg_score"] = part_inputs["assess_cma_avg_score"]
            else:
                part_inputs["assess_avg_score"] = 0.0
        inputs = part_inputs.loc[:, model_features].copy()
        numeric = [
            name for name in model_features if name not in STATIC_FEATURES[:5] + ("disability",)
        ]
        numeric_values = inputs[numeric].apply(pd.to_numeric, errors="coerce")
        invalid = pd.Series(
            np.isinf(numeric_values.to_numpy(dtype=float)).any(axis=1), index=part.index
        )
        scores = np.full(len(part), np.nan)
        contributions = np.zeros((len(part), len(model_features)))
        if (~invalid).any():
            valid_inputs = inputs.loc[~invalid]
            scores[~invalid.to_numpy()] = model.predict_proba(valid_inputs)[:, 1]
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
                        limitations=["Thiếu feature số trong snapshot 33 cột."],
                    )
                )
                continue
            top = np.argsort(-np.abs(contributions[index]))[:3]
            factors = []
            for position in top:
                feature = model_features[position]
                value = row.get(feature) if feature in row else part_inputs.loc[row.name, feature]
                if pd.isna(value):
                    value = "Thiếu dữ liệu"
                if isinstance(value, np.generic):
                    value = value.item()
                factors.append(
                    RiskFactor(
                        feature=feature,
                        observed_value=value,
                        shap_value=float(contributions[index, position]),
                        evidence_id=f"{snapshot_id}:{model_version}:{feature}",
                        source_refs=[snapshot_id],
                    )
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
                        "Điểm bài tập trong OULAD chưa có thời điểm công bố; có nguy cơ temporal leakage.",
                        "SHAP mô tả đóng góp của model, không chứng minh nguyên nhân.",
                    ],
                    shap=shap_metadata,
                )
            )
    for prediction in predictions:
        validate_prediction_schema(prediction.to_dict())
    return predictions
