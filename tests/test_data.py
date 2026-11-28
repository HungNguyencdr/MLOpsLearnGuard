import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from learnguard.contracts import FEATURES
from learnguard.data import build_snapshots, load_oulad, prepare


class DataTests(unittest.TestCase):
    def frames(self):
        key = {"code_module": "AAA", "code_presentation": "2014J"}
        info = pd.DataFrame(
            [
                {
                    **key,
                    "id_student": i,
                    "gender": "F",
                    "region": "East Anglian Region",
                    "highest_education": "A Level or Equivalent",
                    "imd_band": "0-10%",
                    "age_band": "0-35",
                    "num_of_prev_attempts": 0,
                    "studied_credits": 60,
                    "disability": "N",
                    "final_result": result,
                }
                for i, result in [(1, "Fail"), (2, "Withdrawn"), (3, "Pass")]
            ]
        )
        reg = pd.DataFrame(
            [
                {**key, "id_student": i, "date_registration": -2, "date_unregistration": unreg}
                for i, unreg in [(1, None), (2, 27), (3, None)]
            ]
        )
        clicks = pd.DataFrame(
            [
                {**key, "id_student": 1, "id_site": 10, "date": day, "sum_click": amount}
                for day, amount in [(0, 2), (27, 3), (28, 999)]
            ]
        )
        return {
            "studentInfo": info,
            "studentRegistration": reg,
            "studentVle": clicks,
            "vle": pd.DataFrame([{"id_site": 10, "activity_type": "forumng"}]),
            "studentAssessment": pd.DataFrame(
                [
                    {"id_assessment": 5, "id_student": 1, "date_submitted": 14, "score": 80},
                    {"id_assessment": 6, "id_student": 1, "date_submitted": 14, "score": 10},
                    {"id_assessment": 5, "id_student": 3, "date_submitted": 28, "score": 99},
                ]
            ),
            "assessments": pd.DataFrame(
                [{**key, "id_assessment": 5, "date": 15, "assessment_type": "CMA"}]
            ),
        }

    def test_notebook_features_and_cutoff(self):
        output, quality = build_snapshots(self.frames(), "fixture-source")
        self.assertEqual(set(output.id_student), {1, 3})
        self.assertEqual(len(FEATURES), 33)
        self.assertEqual(set(FEATURES).issubset(output.columns), True)
        row = output.set_index("id_student").loc[1]
        self.assertEqual(row.vle_total_clicks, 5)
        self.assertEqual(row.vle_click_forumng, 5)
        self.assertEqual(row.vle_distinct_resources, 1)
        self.assertEqual(row.assess_submitted_count, 1)
        self.assertEqual(row.assess_cma_avg_score, 80)
        self.assertEqual(row.assess_avg_days_late, -1)
        self.assertEqual(output.set_index("id_student").loc[3].assess_cma_avg_score, 0)
        self.assertEqual(quality["cohort_rows"], 2)
        self.assertNotIn("final_result", output)
        self.assertNotIn("date_unregistration", output)

    def test_future_events_do_not_change_features(self):
        frames = self.frames()
        before, _ = build_snapshots(frames, "fixture-source")
        frames["studentVle"].loc[frames["studentVle"].date.eq(28), "sum_click"] = 100000
        frames["studentAssessment"].loc[
            frames["studentAssessment"].date_submitted.eq(28), "score"
        ] = 1
        after, _ = build_snapshots(frames, "fixture-source")
        pd.testing.assert_frame_equal(before, after)

    def test_prepare_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = Path(temp) / "raw"
            raw.mkdir()
            for name, frame in self.frames().items():
                frame.to_csv(raw / f"{name}.csv", index=False)
            loaded, manifest = load_oulad(raw)
            self.assertEqual(len(loaded), 6)
            self.assertEqual(len(manifest["files"]), 6)
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                csv, path = prepare(raw, Path(temp) / "processed")
            self.assertTrue(csv.is_file() and path.is_file())
            self.assertRegex(printed.getvalue(), r"^Drift: \S+ \|")
            manifest = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                manifest["output_sha256"], hashlib.sha256(csv.read_bytes()).hexdigest()
            )
            self.assertTrue(manifest["source_fingerprint"])
            self.assertIn("no_assessment_history", manifest["quality"])
            drift_status = manifest["drift_monitoring"]["status"]
            self.assertIn(f"Drift: {drift_status} |", printed.getvalue())

    def test_snapshot_ids_change_with_raw_source_fingerprint(self):
        first, _ = build_snapshots(self.frames(), source_fingerprint="source-v1")
        second, _ = build_snapshots(self.frames(), source_fingerprint="source-v2")
        self.assertTrue(set(first.snapshot_id).isdisjoint(set(second.snapshot_id)))


if __name__ == "__main__":
    unittest.main()
