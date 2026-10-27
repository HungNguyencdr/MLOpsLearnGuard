"""OULAD ingestion and strictly day-27 feature generation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from .contracts import CUTOFF_DAY, FEATURE_SCHEMA_VERSION, FEATURES

KEY = ["id_student", "code_module", "code_presentation"]
REQUIRED = {
    "studentInfo": KEY + ["final_result"],
    "studentRegistration": KEY + ["date_registration", "date_unregistration"],
    "studentVle": KEY + ["date", "sum_click"],
    "studentAssessment": ["id_assessment", "id_student", "date_submitted", "score"],
    "assessments": ["id_assessment", "code_module", "code_presentation", "date"],
    "courses": ["code_module", "code_presentation"],
}


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_oulad(raw_dir: str | Path) -> tuple[dict[str, pd.DataFrame], dict]:
    raw_dir = Path(raw_dir)
    frames: dict[str, pd.DataFrame] = {}
    manifest: dict = {"source": "OULAD", "cutoff_day": CUTOFF_DAY, "files": {}}
    for name, columns in REQUIRED.items():
        path = raw_dir / f"{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(path)
        frame = pd.read_csv(path)
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{name}: missing columns {sorted(missing)}")
        frames[name] = frame
        manifest["files"][path.name] = {"sha256": _sha(path), "rows": len(frame)}
    for name in ("studentInfo", "studentRegistration", "assessments", "courses"):
        key = (
            KEY
            if name.startswith("student")
            else (["id_assessment"] if name == "assessments" else KEY[1:])
        )
        if frames[name].duplicated(key).any():
            raise ValueError(f"{name}: duplicate key")
    return frames, manifest


def build_snapshots(frames: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Never expose final_result, withdrawal dates or post-cutoff events as features."""
    info = frames["studentInfo"][KEY + ["final_result"]].copy()
    reg = frames["studentRegistration"][KEY + ["date_registration", "date_unregistration"]].copy()
    if info.duplicated(KEY).any() or reg.duplicated(KEY).any():
        raise ValueError("duplicate enrollment key")
    cohort = info.merge(reg, on=KEY, validate="one_to_one", how="inner")
    counts = {"joined": len(cohort)}
    registered = pd.to_numeric(cohort["date_registration"], errors="coerce")
    unregistered = pd.to_numeric(cohort["date_unregistration"], errors="coerce")
    eligible = (
        registered.notna()
        & (registered <= CUTOFF_DAY)
        & (unregistered.isna() | (unregistered > CUTOFF_DAY))
    )
    counts["excluded_not_active_at_cutoff"] = int((~eligible).sum())
    cohort = cohort.loc[eligible].copy()
    result = cohort["final_result"]
    valid_label = result.isin(["Fail", "Pass", "Distinction"]) | (
        result.eq("Withdrawn") & unregistered.loc[cohort.index].gt(CUTOFF_DAY)
    )
    counts["excluded_unknown_or_inconsistent_label"] = int((~valid_label).sum())
    cohort = cohort.loc[valid_label].copy()
    cohort["target"] = cohort["final_result"].isin(["Fail", "Withdrawn"]).astype(int)

    vle = frames["studentVle"][KEY + ["date", "sum_click"]].copy()
    vle["date"] = pd.to_numeric(vle["date"], errors="coerce")
    vle["sum_click"] = pd.to_numeric(vle["sum_click"], errors="coerce")
    if vle[["date", "sum_click"]].isna().any().any() or (vle["sum_click"] < 0).any():
        raise ValueError("studentVle: invalid event date/click count")
    counts["excluded_future_or_prestart_vle_events"] = int(
        (~vle["date"].between(0, CUTOFF_DAY)).sum()
    )
    vle = vle.loc[vle["date"].between(0, CUTOFF_DAY)].copy()
    vle["week"] = (vle["date"] // 7 + 1).astype(int)
    clicks = (
        vle.groupby(KEY, sort=False)
        .agg(
            vle_clicks_days_0_27=("sum_click", "sum"),
            vle_active_days_0_27=("date", "nunique"),
        )
        .reset_index()
    )
    weeks = vle.pivot_table(
        index=KEY, columns="week", values="sum_click", aggfunc="sum", fill_value=0
    )
    weeks = weeks.reindex(columns=[1, 2, 3, 4], fill_value=0)
    weeks.columns = [f"vle_clicks_week_{week}" for week in [1, 2, 3, 4]]
    clicks = clicks.merge(weeks.reset_index(), on=KEY, validate="one_to_one")
    output = cohort[KEY + ["target"]].merge(clicks, on=KEY, how="left", validate="one_to_one")
    for name in FEATURES:
        output[name] = output[name].fillna(0).astype("int64")
    output["cutoff_day"] = CUTOFF_DAY
    output["schema_version"] = FEATURE_SCHEMA_VERSION
    output["snapshot_id"] = (
        output[KEY]
        .astype(str)
        .agg("|".join, axis=1)
        .map(
            lambda key: hashlib.sha256(f"{FEATURE_SCHEMA_VERSION}|{key}".encode()).hexdigest()[:20]
        )
    )
    counts["snapshots"] = len(output)
    counts["zero_vle_activity"] = int(output["vle_active_days_0_27"].eq(0).sum())
    assert not output.duplicated(KEY).any()
    assert "final_result" not in output and "date_unregistration" not in output
    return output[
        KEY + ["snapshot_id", "cutoff_day", "schema_version", *FEATURES, "target"]
    ], counts


def prepare(raw_dir: str | Path, output_dir: str | Path) -> tuple[Path, Path]:
    frames, manifest = load_oulad(raw_dir)
    snapshots, counts = build_snapshots(frames)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "features_day27.csv"
    snapshots.to_csv(csv_path, index=False)
    manifest["feature_schema_version"] = FEATURE_SCHEMA_VERSION
    manifest["quality"] = counts
    manifest["output_sha256"] = _sha(csv_path)
    manifest_path = output_dir / "data_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return csv_path, manifest_path
