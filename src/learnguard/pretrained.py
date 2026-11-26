"""Research-only scoring of legacy notebook models stored outside the serving package."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from .contracts import FEATURE_SCHEMA_VERSION, FEATURES

LEGACY_MODEL_DIR = Path(__file__).resolve().parents[2] / "artifacts" / "models" / "legacy"
MANIFEST_PATH = LEGACY_MODEL_DIR / "pretrained_models.json"
LEGACY_FEATURE_SCHEMA = "oulad-notebook-day27-v1"
IDENTITY_COLUMNS = ("id_student", "code_module", "code_presentation", "snapshot_id")
FORBIDDEN_COLUMNS = {"target", "final_result", "date_unregistration"}


def pretrained_manifest() -> dict:
    """Read metadata without deserializing either pickle file."""
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def load_pretrained_model(name: str):
    """Load a checked model only with its original scikit-learn runtime."""
    manifest = pretrained_manifest()
    # The legacy registry stays on the schema its pickles were trained with; the app
    # moved to v2 when assess_avg_score became the CMA-only assess_cma_avg_score.
    if manifest.get("feature_schema") not in {FEATURE_SCHEMA_VERSION, LEGACY_FEATURE_SCHEMA}:
        raise ValueError("pretrained registry feature schema does not match application")
    # These pickles predate the CMA-only score rename, so the registry keeps its
    # historical column name; everything else must stay on the app allowlist.
    registry_features = list(manifest.get("features", []))
    if len(registry_features) != len(FEATURES) or set(registry_features) - {
        "assess_avg_score",
    } != set(FEATURES) - {"assess_cma_avg_score"}:
        raise ValueError("pretrained registry feature schema does not match application")
    if name not in manifest["models"]:
        raise ValueError(f"unknown pretrained model: {name}")
    threshold = manifest.get("thresholds", {}).get(name)
    if not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ValueError(f"{name} has invalid threshold metadata")
    expected_version = manifest["runtime_sklearn_version"]
    if sklearn.__version__ != expected_version:
        raise RuntimeError(
            f"{name} requires scikit-learn {expected_version}; installed {sklearn.__version__}"
        )
    entry = manifest["models"][name]
    path = LEGACY_MODEL_DIR / entry["file"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError(f"{name} artifact checksum mismatch")
    model = joblib.load(path)
    expected_features = entry.get("features") or manifest["features"]
    if list(getattr(model, "feature_names_in_", [])) != expected_features:
        raise ValueError(f"{name} artifact feature schema mismatch")
    if not hasattr(model, "predict_proba") or list(getattr(model, "classes_", [])) != [0, 1]:
        raise ValueError(f"{name} must be a binary probability classifier with classes [0, 1]")
    return model


def score_pretrained_models(
    frame: pd.DataFrame, names: Iterable[str] = ("lgb", "lr")
) -> pd.DataFrame:
    """Return class-1 probabilities without assigning risk labels or importing to the day-27 DB."""
    names = tuple(names)
    manifest = pretrained_manifest()
    if not names or len(set(names)) != len(names):
        raise ValueError("select one or more distinct pretrained models")
    if unknown := set(names) - set(manifest["models"]):
        raise ValueError(f"unknown pretrained models: {sorted(unknown)}")
    expected_base = manifest["features"]
    # Legacy artifacts disagree on the score column, so accept the union of their
    # declared inputs; each model is still scored on exactly its own feature list.
    allowed_fields = set(expected_base)
    for entry in manifest["models"].values():
        allowed_fields.update(entry.get("features") or ())
    if forbidden := FORBIDDEN_COLUMNS & set(frame.columns):
        raise ValueError(f"pretrained input contains target/outcome fields: {sorted(forbidden)}")
    if extra := set(frame.columns) - allowed_fields - set(IDENTITY_COLUMNS):
        raise ValueError(f"pretrained input has unapproved fields: {sorted(extra)}")
    if frame.empty:
        raise ValueError("pretrained input has no rows")

    result = pd.DataFrame({"row_number": np.arange(1, len(frame) + 1)}, index=frame.index)
    for column in IDENTITY_COLUMNS:
        if column in frame:
            result[column] = frame[column]

    for name in names:
        entry = manifest["models"][name]
        expected = entry.get("features") or expected_base
        missing = set(expected) - set(frame.columns)
        if missing:
            raise ValueError(f"pretrained input missing features: {sorted(missing)}")

        inputs = frame.loc[:, expected]
        model = load_pretrained_model(name)
        scores = np.asarray(model.predict_proba(inputs), dtype=float)
        if (
            scores.shape != (len(frame), 2)
            or not np.isfinite(scores).all()
            or (scores < 0).any()
            or (scores > 1).any()
        ):
            raise ValueError(f"{name} returned invalid probabilities")
        result[f"{name}_class_1_probability"] = scores[:, 1]
    return result
