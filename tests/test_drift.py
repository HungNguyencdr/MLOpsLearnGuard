"""Unit tests for automated temporal data drift detection."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from learnguard.drift import (
    compute_psi,
    evaluate_temporal_drift,
    format_drift_summary,
    write_drift_report,
)


class DriftDetectionTests(unittest.TestCase):
    def test_psi_stable_vs_shifted_distribution(self) -> None:
        rng = np.random.default_rng(42)
        reference = pd.Series(rng.normal(loc=100.0, scale=15.0, size=500))
        same = pd.Series(rng.normal(loc=100.5, scale=15.0, size=500))
        shifted = pd.Series(rng.normal(loc=160.0, scale=20.0, size=500))

        self.assertLess(compute_psi(reference, same), 0.1)
        self.assertGreater(compute_psi(reference, shifted), 0.2)

    def test_psi_handles_constant_feature(self) -> None:
        zeros = pd.Series([0.0] * 100)
        self.assertEqual(compute_psi(zeros, zeros), 0.0)
        self.assertGreater(compute_psi(zeros, pd.Series([5.0] * 100)), 0.2)

    def test_evaluate_temporal_drift_detects_shift_across_years(self) -> None:
        rng = np.random.default_rng(7)
        size = 120
        frames = [
            pd.DataFrame(
                {
                    "code_presentation": [presentation] * size,
                    "vle_total_clicks": rng.normal(clicks_mean, 30, size=size),
                    "assess_cma_avg_score": rng.normal(score_mean, 10, size=size),
                }
            )
            for presentation, clicks_mean, score_mean in [
                ("2013B", 200, 75),
                ("2014J", 80, 74),  # strong downward shift in clicks only
            ]
        ]
        report = evaluate_temporal_drift(
            pd.concat(frames, ignore_index=True),
            monitored_features=("vle_total_clicks", "assess_cma_avg_score"),
            min_samples=50,
        )

        self.assertEqual(report["status"], "INVESTIGATE")
        self.assertEqual(report["cohorts"]["reference_years"], [2013])
        self.assertEqual(report["cohorts"]["current_year"], 2014)
        self.assertEqual(report["cohorts"]["reference_count"], size)
        self.assertEqual(report["cohorts"]["current_count"], size)
        self.assertEqual(report["features"]["vle_total_clicks"]["status"], "INVESTIGATE")
        self.assertEqual(report["features"]["assess_cma_avg_score"]["status"], "OK")

    def test_single_cohort_year_reports_insufficient_cohorts(self) -> None:
        snapshots = pd.DataFrame(
            {"code_presentation": ["2014J"] * 60, "vle_total_clicks": range(60)}
        )
        report = evaluate_temporal_drift(snapshots)
        self.assertEqual(report["status"], "INSUFFICIENT_COHORTS")
        self.assertEqual(report["cohorts"]["available_years"], [2014])

    def test_summary_lists_only_flagged_features(self) -> None:
        report = {
            "status": "INVESTIGATE",
            "features": {
                "vle_total_clicks": {"psi": 0.31, "status": "INVESTIGATE"},
                "studied_credits": {"psi": 0.12, "status": "WARN"},
                "assess_avg_days_late": {"psi": 0.01, "status": "OK"},
            },
        }

        self.assertEqual(
            format_drift_summary(report),
            "Drift: INVESTIGATE | vle_total_clicks psi=0.31 INVESTIGATE, "
            "studied_credits psi=0.12 WARN",
        )

    def test_summary_for_clean_report_and_missing_comparison(self) -> None:
        clean = format_drift_summary(
            {"status": "OK", "features": {"a": {"psi": 0.0, "status": "OK"}}}
        )
        self.assertEqual(clean, "Drift: OK | no feature at or above PSI 0.1")

        incomplete = format_drift_summary(
            evaluate_temporal_drift(
                pd.DataFrame({"code_presentation": ["2014J"] * 60, "vle_total_clicks": range(60)})
            )
        )
        self.assertTrue(incomplete.startswith("Drift: INSUFFICIENT_COHORTS | Need at least 2"))

    def test_insufficient_sample_handled_gracefully(self) -> None:
        small_df = pd.DataFrame(
            {
                "code_presentation": ["2013B"] * 10 + ["2014B"] * 10,
                "vle_total_clicks": range(20),
            }
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = write_drift_report(small_df, Path(tmpdir))
            payload = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report_path.name, "drift_report.json")
            self.assertEqual(payload["status"], "INSUFFICIENT_SAMPLE")
            self.assertEqual(payload["features"], {})


if __name__ == "__main__":
    unittest.main()
