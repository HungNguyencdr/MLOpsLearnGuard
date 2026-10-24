"""Reproducible training, held-out evaluation and batch inference."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    RiskFactor,
    RiskPrediction,
    StudentKey,
)

SEED = 42


def validate_snapshots(
    frame: pd.DataFrame, with_target: bool = True, allow_invalid_values: bool = False
) -> None:
    required = {
        "id_student",
        "code_module",
        "code_presentation",
        "snapshot_id",
        "cutoff_day",
        "schema_version",
        *FEATURES,
    }
    if with_target:
        required.add("target")
    if not required.issubset(frame.columns):
        raise ValueError(f"snapshot missing {sorted(required - set(frame.columns))}")
    allowed = required if with_target else required | {"target"}
    if set(frame.columns) - allowed:
        raise ValueError(f"unapproved snapshot fields: {sorted(set(frame.columns) - allowed)}")
    if (frame.cutoff_day != CUTOFF_DAY).any() or (
        frame.schema_version != FEATURE_SCHEMA_VERSION
    ).any():
        raise ValueError("cutoff/schema mismatch")
    if frame.duplicated(["id_student", "code_module", "code_presentation"]).any():
        raise ValueError("duplicate prediction unit")
    if not allow_invalid_values:
        values = frame[list(FEATURES)]
        if values.isna().any().any() or not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError("missing or non-finite features")
        if (values < 0).any().any():
            raise ValueError("negative feature")
    if with_target and not frame.target.isin([0, 1]).all():
        raise ValueError("target must be binary")


def _metrics(y_true, scores, threshold: float) -> dict:
    predicted = (scores >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, predicted, labels=[0, 1]).ravel()
    top_k = max(1, int(np.ceil(0.1 * len(scores))))
    top = np.argsort(-scores)[:top_k]
    positives = int(np.sum(y_true))
    return {
        "precision": float(precision_score(y_true, predicted, zero_division=0)),
        "recall": float(recall_score(y_true, predicted, zero_division=0)),
        "f1": float(f1_score(y_true, predicted, zero_division=0)),
        "pr_auc": float(average_precision_score(y_true, scores)) if positives else None,
        "fpr": float(fp / (fp + tn)) if fp + tn else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "flagged_fraction": float(np.mean(predicted)),
        "precision_at_10_percent": float(np.mean(np.asarray(y_true)[top])),
        "recall_at_10_percent": float(np.sum(np.asarray(y_true)[top]) / positives)
        if positives
        else None,
    }


def _threshold(y_true, scores) -> float:
    candidates = np.unique(np.concatenate(([0.0, 1.0], scores)))
    ranked = [(f1_score(y_true, scores >= t, zero_division=0), float(t)) for t in candidates]
    return max(ranked, key=lambda pair: (pair[0], pair[1]))[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def train(snapshot_csv: str | Path, artifact_dir: str | Path) -> Path:
    snapshot_csv, artifact_dir = Path(snapshot_csv), Path(artifact_dir)
    frame = pd.read_csv(snapshot_csv, dtype={"id_student": str})
    validate_snapshots(frame)
    groups = frame.id_student.astype(str)
    if groups.nunique() < 12 or frame.target.nunique() != 2:
        raise ValueError("need >=12 distinct students and both classes for a meaningful split")
    outer = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED)
    train_val_idx, test_idx = next(outer.split(frame, frame.target, groups))
    train_val = frame.iloc[train_val_idx]
    inner = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=SEED + 1)
    train_local, val_local = next(inner.split(train_val, train_val.target, train_val.id_student))
    partitions = {
        "train": train_val.iloc[train_local],
        "validation": train_val.iloc[val_local],
        "test": frame.iloc[test_idx],
    }
    if any(part.target.nunique() != 2 for part in partitions.values()):
        raise ValueError("a split lacks a class; add data or revise split policy")
    X = {name: part[list(FEATURES)] for name, part in partitions.items()}
    y = {name: part.target.to_numpy() for name, part in partitions.items()}
    candidates = {
        "logistic_regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED)
        ),
        "lightgbm": LGBMClassifier(
            n_estimators=100,
            max_depth=4,
            num_leaves=15,
            learning_rate=0.05,
            min_child_samples=5,
            verbosity=-1,
            random_state=SEED,
            n_jobs=1,
        ),
    }
    validation = {}
    for name, model in candidates.items():
        model.fit(X["train"], y["train"])
        scores = model.predict_proba(X["validation"])[:, 1]
        threshold = _threshold(y["validation"], scores)
        validation[name] = {
            "threshold": threshold,
            "metrics": _metrics(y["validation"], scores, threshold),
        }
    selected = max(
        validation, key=lambda name: (validation[name]["metrics"]["f1"], name == "lightgbm")
    )
    model = candidates[selected]
    threshold = validation[selected]["threshold"]
    test_scores = model.predict_proba(X["test"])[:, 1]
    version = f"{selected}-{hashlib.sha256(snapshot_csv.read_bytes()).hexdigest()[:12]}"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = artifact_dir / f"{version}.joblib"
    joblib.dump(model, artifact_path)
    manifest = {
        "model_version": version,
        "model_kind": selected,
        "artifact": artifact_path.name,
        "artifact_sha256": _sha(artifact_path),
        "dataset_sha256": _sha(snapshot_csv),
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": list(FEATURES),
        "cutoff_day": CUTOFF_DAY,
        "seed": SEED,
        "threshold": threshold,
        "selection_metric": "validation_f1",
        "validation": validation,
        "test": _metrics(y["test"], test_scores, threshold),
        "split": {name: part.snapshot_id.astype(str).tolist() for name, part in partitions.items()},
        "test_slices": {
            f"{module}|{presentation}": _metrics(
                part.target.to_numpy(), model.predict_proba(part[list(FEATURES)])[:, 1], threshold
            )
            for (module, presentation), part in partitions["test"].groupby(
                ["code_module", "code_presentation"]
            )
        },
    }
    path = artifact_dir / f"{version}.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


def load_artifact(manifest_path: str | Path):
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if Path(manifest["artifact"]).name != manifest["artifact"]:
        raise ValueError("artifact must reside beside manifest")
    model_path = manifest_path.parent / manifest["artifact"]
    if _sha(model_path) != manifest["artifact_sha256"]:
        raise ValueError("model artifact checksum mismatch")
    if manifest["features"] != list(FEATURES) or manifest["cutoff_day"] != CUTOFF_DAY:
        raise ValueError("artifact feature contract mismatch")
    return joblib.load(model_path), manifest


def _shap_values(model, row: pd.DataFrame, kind: str) -> np.ndarray:
    import shap

    if kind == "lightgbm":
        values = shap.TreeExplainer(model).shap_values(row)
        if isinstance(values, list):
            values = values[-1]
    else:
        scaler, logistic = model.steps[0][1], model.steps[1][1]
        values = shap.LinearExplainer(logistic, np.zeros((1, len(FEATURES)))).shap_values(
            scaler.transform(row)
        )
    values = np.asarray(values)
    if values.ndim == 3:
        values = values[:, :, -1]
    return values


def predict_rows(frame: pd.DataFrame, manifest_path: str | Path) -> list[RiskPrediction]:
    validate_snapshots(frame, with_target=False, allow_invalid_values=True)
    model, manifest = load_artifact(manifest_path)
    numeric = frame[list(FEATURES)].apply(pd.to_numeric, errors="coerce")
    valid = np.isfinite(numeric.to_numpy()).all(axis=1) & (numeric.to_numpy() >= 0).all(axis=1)
    scores = np.full(len(frame), np.nan)
    contributions = np.zeros((len(frame), len(FEATURES)))
    if valid.any():
        valid_rows = numeric.loc[valid].astype(float)
        scores[valid] = model.predict_proba(valid_rows)[:, 1]
        contributions[valid] = _shap_values(model, valid_rows, manifest["model_kind"])
    predictions = []
    for index, (_, row) in enumerate(frame.iterrows()):
        student_key = StudentKey(
            str(row.id_student), str(row.code_module), str(row.code_presentation)
        )
        prediction_id = hashlib.sha256(
            f"{row.snapshot_id}|{manifest['model_version']}".encode()
        ).hexdigest()[:24]
        if not valid[index]:
            predictions.append(
                RiskPrediction(
                    prediction_id=prediction_id,
                    student_key=student_key,
                    cutoff_day=CUTOFF_DAY,
                    status="INSUFFICIENT_DATA",
                    model_version=manifest["model_version"],
                    feature_snapshot_id=str(row.snapshot_id),
                    limitations=[
                        "Thiếu hoặc sai định dạng feature; hệ thống không tạo risk score."
                    ],
                )
            )
            continue
        score = float(scores[index])
        row_contributions = contributions[index]
        positions = np.argsort(-np.abs(row_contributions))[:3]
        factors = [
            RiskFactor(
                feature=FEATURES[pos],
                observed_value=int(row[FEATURES[pos]]),
                shap_value=float(row_contributions[pos]),
                evidence_id=f"{row.snapshot_id}:{manifest['model_version']}:{FEATURES[pos]}",
                source_refs=[str(row.snapshot_id)],
            )
            for pos in positions
        ]
        predictions.append(
            RiskPrediction(
                prediction_id=prediction_id,
                student_key=student_key,
                cutoff_day=CUTOFF_DAY,
                status="READY",
                risk_score=score,
                predicted_label=int(score >= manifest["threshold"]),
                threshold=float(manifest["threshold"]),
                model_version=manifest["model_version"],
                feature_snapshot_id=str(row.snapshot_id),
                risk_factors=factors,
                limitations=[
                    "Chỉ sử dụng tín hiệu LMS đến hết ngày 27; SHAP không chứng minh nguyên nhân."
                ],
            )
        )
    return predictions
