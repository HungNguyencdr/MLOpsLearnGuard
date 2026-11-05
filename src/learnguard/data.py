"""Reproduce the 33 input features in scripts/ouladdataminer.ipynb."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from .contracts import (
    ASSESSMENT_FEATURES,
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    STATIC_FEATURES,
    VLE_ACTIVITY_TYPES,
    VLE_FEATURES,
)

KEY = ["code_module", "code_presentation", "id_student"]
REQUIRED = {
    "studentInfo": KEY + list(STATIC_FEATURES[:-1]) + ["final_result"],
    "studentRegistration": KEY + ["date_registration", "date_unregistration"],
    "studentVle": KEY + ["id_site", "date", "sum_click"],
    "vle": ["id_site", "activity_type"],
    "studentAssessment": ["id_assessment", "id_student", "date_submitted", "score"],
    "assessments": ["id_assessment", "code_module", "code_presentation", "date", "assessment_type"],
}


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_oulad(raw_dir: str | Path) -> tuple[dict[str, pd.DataFrame], dict]:
    raw_dir = Path(raw_dir)
    frames = {}
    manifest = {"source": "OULAD", "cutoff_day": CUTOFF_DAY, "files": {}}
    for name, columns in REQUIRED.items():
        path = raw_dir / f"{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(path)
        frame = pd.read_csv(path, na_values=["?"])
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{name}: missing columns {sorted(missing)}")
        frames[name] = frame
        manifest["files"][path.name] = {"sha256": _sha(path), "rows": len(frame)}
    for name, key in (
        ("studentInfo", KEY),
        ("studentRegistration", KEY),
        ("vle", ["id_site"]),
        ("assessments", ["id_assessment"]),
    ):
        if frames[name].duplicated(key).any():
            raise ValueError(f"{name}: duplicate key")
    return frames, manifest


def build_snapshots(
    frames: dict[str, pd.DataFrame], source_fingerprint: str | None = None
) -> tuple[pd.DataFrame, dict]:
    """Match notebook cohort and feature calculations at the day-27 cutoff."""
    info = frames["studentInfo"]
    reg = frames["studentRegistration"]
    valid_reg = reg[reg.date_unregistration.isna() | (reg.date_unregistration > CUTOFF_DAY)]
    cohort = info.merge(
        valid_reg[KEY + ["date_registration"]], on=KEY, how="inner", validate="one_to_one"
    ).copy()
    cohort["target"] = cohort.final_result.isin(["Fail", "Withdrawn"]).astype(int)
    counts = {"cohort_rows": len(cohort)}

    clicks = frames["studentVle"]
    clicks = clicks[clicks.date.between(0, CUTOFF_DAY)].merge(
        frames["vle"][["id_site", "activity_type"]],
        on="id_site",
        how="left",
        validate="many_to_one",
    )
    general = (
        clicks.groupby(KEY)
        .agg(
            vle_total_clicks=("sum_click", "sum"),
            vle_active_days=("date", "nunique"),
            vle_distinct_resources=("id_site", "nunique"),
        )
        .reset_index()
    )
    activity = clicks.pivot_table(
        index=KEY, columns="activity_type", values="sum_click", aggfunc="sum", fill_value=0
    ).reindex(columns=VLE_ACTIVITY_TYPES, fill_value=0)
    activity.columns = [f"vle_click_{name}" for name in activity.columns]
    vle_features = general.merge(activity.reset_index(), on=KEY, how="left", validate="one_to_one")

    submitted = frames["studentAssessment"].merge(
        frames["assessments"][
            ["id_assessment", "code_module", "code_presentation", "date", "assessment_type"]
        ],
        on="id_assessment",
        how="inner",
        validate="many_to_one",
    )
    submitted = submitted[submitted.date_submitted.between(0, CUTOFF_DAY)].copy()
    submitted["days_late"] = submitted.date_submitted - submitted.date
    assessment_features = (
        submitted.groupby(KEY)
        .agg(
            assess_submitted_count=("id_assessment", "count"),
            assess_avg_score=("score", "mean"),
            assess_avg_days_late=("days_late", "mean"),
        )
        .reset_index()
    )

    output = (
        cohort[KEY + ["target", *STATIC_FEATURES]]
        .merge(vle_features, on=KEY, how="left", validate="one_to_one")
        .merge(assessment_features, on=KEY, how="left", validate="one_to_one")
    )
    output[list(VLE_FEATURES) + list(ASSESSMENT_FEATURES)] = output[
        list(VLE_FEATURES) + list(ASSESSMENT_FEATURES)
    ].fillna(0)
    output["cutoff_day"] = CUTOFF_DAY
    output["schema_version"] = FEATURE_SCHEMA_VERSION
    output["snapshot_id"] = (
        output[KEY]
        .astype(str)
        .agg("|".join, axis=1)
        .map(
            lambda key: hashlib.sha256(
                f"{FEATURE_SCHEMA_VERSION}|{source_fingerprint or 'unspecified-source'}|{key}".encode()
            ).hexdigest()[:20]
        )
    )
    counts.update(
        {
            "snapshots": len(output),
            "zero_vle_activity": int(output.vle_active_days.eq(0).sum()),
            "assessment_history": len(assessment_features),
            "no_assessment_history": int(output.assess_submitted_count.eq(0).sum()),
            "missing_feature_values": {
                name: int(output[name].isna().sum()) for name in FEATURES if output[name].isna().any()
            },
        }
    )
    return output[
        KEY + ["snapshot_id", "cutoff_day", "schema_version", *FEATURES, "target"]
    ], counts


def prepare(raw_dir: str | Path, output_dir: str | Path) -> tuple[Path, Path]:
    frames, manifest = load_oulad(raw_dir)
    source_fingerprint = hashlib.sha256(
        json.dumps(
            {name: details["sha256"] for name, details in sorted(manifest["files"].items())},
            sort_keys=True,
        ).encode()
    ).hexdigest()
    snapshots, counts = build_snapshots(frames, source_fingerprint=source_fingerprint)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "features_day27.csv"
    snapshots.to_csv(csv_path, index=False)
    manifest.update(
        {
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "source_fingerprint": source_fingerprint,
            "quality": counts,
            "output_sha256": _sha(csv_path),
            "assessment_score_availability_verified": False,
        }
    )
    manifest_path = output_dir / "data_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return csv_path, manifest_path
