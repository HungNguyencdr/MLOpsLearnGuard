"""Automated temporal cohort data drift detection (PSI) for LearnGuard."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .contracts import CUTOFF_DAY, FEATURE_SCHEMA_VERSION

# Behavioral & assessment features prioritized for drift monitoring.
DEFAULT_MONITORED_FEATURES: tuple[str, ...] = (
    "vle_total_clicks",
    "vle_active_days",
    "vle_distinct_resources",
    "assess_submitted_count",
    "assess_cma_avg_score",
    "assess_avg_days_late",
    "studied_credits",
)

MIN_SAMPLE_SIZE = 50
PSI_WARNING_THRESHOLD = 0.1
PSI_DRIFT_THRESHOLD = 0.2
# Quantile bins are capped so every bucket keeps enough reference observations;
# PSI on small cohorts is dominated by sampling noise otherwise.
MIN_REFERENCE_PER_BIN = 100
SEVERITY = {"OK": 0, "WARN": 1, "INVESTIGATE": 2}


def _finite_values(series: pd.Series) -> np.ndarray:
    """Numeric, finite view of one column; non-numeric and nulls are dropped."""
    values = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    return values[np.isfinite(values)]


def _effective_bins(reference_size: int, requested_bins: int) -> int:
    """Reduce bin count on small references so PSI stays below its noise floor."""
    return max(2, min(requested_bins, reference_size // MIN_REFERENCE_PER_BIN))


def compute_psi(
    reference: pd.Series,
    current: pd.Series,
    bins: int = 10,
    eps: float = 1e-6,
) -> float:
    """Population Stability Index between a reference and a current numeric series."""
    ref_clean = _finite_values(reference)
    cur_clean = _finite_values(current)
    if len(ref_clean) == 0 or len(cur_clean) == 0:
        return 0.0

    # Bucket edges come from the reference distribution only.
    bins = _effective_bins(len(ref_clean), bins)
    edges = np.unique(np.quantile(ref_clean, np.linspace(0.0, 1.0, bins + 1)))
    if len(edges) < 3:
        # Constant or near-constant feature (e.g. no CMA attempt by the cutoff):
        # one median split keeps both sides on the same boundaries. The edge is
        # nudged by one ULP because np.histogram puts values equal to an interior
        # edge in the upper bin, which would leave a constant feature unsplit.
        split = np.nextafter(float(np.median(ref_clean)), np.inf)
        edges = np.array([-np.inf, split, np.inf])
    else:
        edges[0] = -np.inf
        edges[-1] = np.inf
    ref_counts, _ = np.histogram(ref_clean, bins=edges)
    cur_counts, _ = np.histogram(cur_clean, bins=edges)

    ref_prop = np.clip(ref_counts / len(ref_clean), eps, None)
    cur_prop = np.clip(cur_counts / len(cur_clean), eps, None)
    ref_prop = ref_prop / ref_prop.sum()
    cur_prop = cur_prop / cur_prop.sum()

    psi_value = float(np.sum((cur_prop - ref_prop) * np.log(cur_prop / ref_prop)))
    return round(max(0.0, psi_value), 6)


def _extract_cohort_year(code_presentation: pd.Series) -> pd.Series:
    """4-digit year prefix of OULAD presentation codes (e.g. ``2013B`` -> 2013)."""
    return pd.to_numeric(code_presentation.astype(str).str.slice(0, 4), errors="coerce")


def _mean(series: pd.Series) -> float | None:
    value = float(pd.to_numeric(series, errors="coerce").mean())
    return round(value, 4) if math.isfinite(value) else None


def _classify(psi_value: float) -> str:
    if psi_value >= PSI_DRIFT_THRESHOLD:
        return "INVESTIGATE"
    return "WARN" if psi_value >= PSI_WARNING_THRESHOLD else "OK"


def _envelope(status: str, **fields: Any) -> dict[str, Any]:
    """Report header shared by every outcome; ``fields`` carry outcome detail."""
    return {
        "status": status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cutoff_day": CUTOFF_DAY,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": {},
        **fields,
    }


def evaluate_temporal_drift(
    snapshots: pd.DataFrame,
    monitored_features: tuple[str, ...] = DEFAULT_MONITORED_FEATURES,
    min_samples: int = MIN_SAMPLE_SIZE,
) -> dict[str, Any]:
    """Compare the latest cohort year against all earlier years and compute PSI per feature."""
    if "code_presentation" not in snapshots.columns:
        return _envelope("UNKNOWN", reason="Missing code_presentation column")

    years = _extract_cohort_year(snapshots["code_presentation"])
    valid_years = sorted(years.dropna().astype(int).unique().tolist())
    if len(valid_years) < 2:
        return _envelope(
            "INSUFFICIENT_COHORTS",
            reason=f"Need at least 2 distinct cohort years to compare, found: {valid_years}",
            cohorts={"available_years": valid_years},
        )

    current_year = valid_years[-1]
    ref_df = snapshots[years < current_year]
    cur_df = snapshots[years == current_year]
    cohorts = {
        "reference_years": valid_years[:-1],
        "current_year": current_year,
        "reference_count": len(ref_df),
        "current_count": len(cur_df),
    }
    if len(ref_df) < min_samples or len(cur_df) < min_samples:
        return _envelope(
            "INSUFFICIENT_SAMPLE",
            reason=f"Sample size below minimum ({min_samples})",
            cohorts=cohorts,
        )

    feature_reports: dict[str, dict[str, Any]] = {}
    for column in monitored_features:
        if column not in snapshots.columns:
            continue
        psi_value = compute_psi(ref_df[column], cur_df[column])
        feature_reports[column] = {
            "psi": psi_value,
            "status": _classify(psi_value),
            "reference_mean": _mean(ref_df[column]),
            "current_mean": _mean(cur_df[column]),
        }

    overall_status = max(
        (report["status"] for report in feature_reports.values()),
        key=SEVERITY.__getitem__,
        default="OK",
    )
    return _envelope(
        overall_status,
        thresholds={
            "warn": PSI_WARNING_THRESHOLD,
            "investigate": PSI_DRIFT_THRESHOLD,
            "min_samples": min_samples,
        },
        cohorts=cohorts,
        features=feature_reports,
    )


def write_drift_report(snapshots: pd.DataFrame, output_dir: str | Path) -> Path:
    """Evaluate drift and persist ``drift_report.json`` inside ``output_dir``."""
    report = evaluate_temporal_drift(snapshots)
    report_path = Path(output_dir) / "drift_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report_path


def format_drift_summary(report: dict[str, Any]) -> str:
    """One console line with the overall status and every non-OK feature."""
    flagged = ", ".join(
        f"{name} psi={details['psi']} {details['status']}"
        for name, details in report.get("features", {}).items()
        if details["status"] != "OK"
    )
    detail = flagged or report.get("reason")
    no_drift = f"no feature at or above PSI {PSI_WARNING_THRESHOLD}"
    return f"Drift: {report['status']} | {detail or no_drift}"
