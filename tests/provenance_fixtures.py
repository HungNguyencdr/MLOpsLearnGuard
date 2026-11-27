"""Shared test fixtures that give predictions verified provenance.

API tests must seed the same structures production writes: a populated
``feature_snapshots`` row with the full feature allowlist and risk factors whose
``source_refs`` point at that snapshot. The API rejects predictions without that
provenance in every environment, so fixtures may not rely on test-only flags.

Usage::

    prediction, snapshots = with_verified_provenance(prediction)
    insert_predictions(db, [prediction], manifest, run_id, key, request_id, snapshots=snapshots)
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import is_dataclass, replace
from typing import Any

from learnguard.contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    RiskPrediction,
)


def snapshot_features(prediction: RiskPrediction | dict[str, Any]) -> dict:
    """Full feature map, with each factor's observed value written into its feature."""
    features: dict = dict.fromkeys(FEATURES, 0)
    factors = prediction.risk_factors if is_dataclass(prediction) else prediction["risk_factors"]
    for factor in factors:
        feature = factor.feature if is_dataclass(factor) else factor["feature"]
        observed_value = factor.observed_value if is_dataclass(factor) else factor["observed_value"]
        if feature not in FEATURES:
            raise ValueError(f"fixture evidence feature is outside the schema: {feature}")
        if observed_value is None:
            raise ValueError(f"fixture evidence cannot point to a missing feature: {feature}")
        features[feature] = observed_value
    return features


def with_verified_provenance(
    predictions: RiskPrediction | dict[str, Any] | list[RiskPrediction | dict[str, Any]],
) -> tuple[RiskPrediction | dict[str, Any] | list, dict[str, dict]]:
    """Return predictions with snapshot-linked risk factors plus the snapshot map.

    Every ``RiskFactor`` gets ``source_refs=[feature_snapshot_id]`` and every
    referenced snapshot gets a full feature row, which is what
    ``learnguard.api._student_prediction`` verifies before serving a prediction.
    """
    single = isinstance(predictions, (RiskPrediction, dict))
    items = [predictions] if single else list(predictions)

    verified = []
    snapshots: dict[str, dict] = {}
    for prediction in items:
        if not isinstance(prediction, (RiskPrediction, dict)):
            raise TypeError("prediction fixture must be RiskPrediction or a prediction dictionary")
        snapshot_id = (
            prediction.feature_snapshot_id
            if isinstance(prediction, RiskPrediction)
            else prediction.get("feature_snapshot_id")
        )
        if not isinstance(snapshot_id, str) or not snapshot_id.strip():
            raise ValueError("fixture prediction requires a feature_snapshot_id")
        refs = [snapshot_id]
        if isinstance(prediction, RiskPrediction):
            factors = [
                replace(factor, source_refs=list(refs)) for factor in prediction.risk_factors
            ]
            verified.append(replace(prediction, risk_factors=factors))
            features = snapshot_features(prediction)
            key = {
                "id_student": prediction.student_key.id_student,
                "code_module": prediction.student_key.code_module,
                "code_presentation": prediction.student_key.code_presentation,
            }
        else:
            item = deepcopy(prediction)
            item["risk_factors"] = [
                {**factor, "source_refs": list(refs)} for factor in item.get("risk_factors", [])
            ]
            item.setdefault("cutoff_day", CUTOFF_DAY)
            item["snapshot_student_key"] = dict(
                item.get("student_key")
                or {
                    "id_student": item.get("student_id") or item.get("id_student"),
                    "code_module": item.get("module") or item.get("code_module"),
                    "code_presentation": item.get("presentation") or item.get("code_presentation"),
                }
            )
            item["snapshot_cutoff_day"] = item["cutoff_day"]
            item["snapshot_schema_version"] = FEATURE_SCHEMA_VERSION
            item["features"] = snapshot_features(item)
            verified.append(item)
            features = item["features"]
            key = item["snapshot_student_key"]
        snapshots[snapshot_id] = features
        if isinstance(prediction, RiskPrediction):
            continue
        verified[-1]["snapshot_student_key"] = key

    if single:
        result = verified[0]
        if isinstance(result, RiskPrediction):
            return result, snapshots
        return result, snapshots
    return verified, snapshots
