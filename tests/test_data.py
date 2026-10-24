import tempfile
import unittest
from pathlib import Path

import pandas as pd

from learnguard.data import build_snapshots, load_oulad, prepare


class DataTests(unittest.TestCase):
    def frames(self):
        key = {"code_module": "AAA", "code_presentation": "2014J"}
        info = pd.DataFrame(
            [
                {**key, "id_student": 1, "final_result": "Fail"},
                {**key, "id_student": 2, "final_result": "Withdrawn"},
                {**key, "id_student": 3, "final_result": "Withdrawn"},
                {**key, "id_student": 4, "final_result": "Pass"},
                {**key, "id_student": 5, "final_result": "Withdrawn"},
            ]
        )
        reg = pd.DataFrame(
            [
                {**key, "id_student": 1, "date_registration": -2, "date_unregistration": None},
                {**key, "id_student": 2, "date_registration": -2, "date_unregistration": 27},
                {**key, "id_student": 3, "date_registration": -2, "date_unregistration": 28},
                {**key, "id_student": 4, "date_registration": -2, "date_unregistration": None},
                {**key, "id_student": 5, "date_registration": -2, "date_unregistration": None},
            ]
        )
        vle = pd.DataFrame(
            [
                {**key, "id_student": 1, "date": 0, "sum_click": 2},
                {**key, "id_student": 1, "date": 27, "sum_click": 3},
                {**key, "id_student": 1, "date": 28, "sum_click": 999},
                {**key, "id_student": 1, "date": -1, "sum_click": 999},
                {**key, "id_student": 4, "date": 20, "sum_click": 7},
            ]
        )
        return {
            "studentInfo": info,
            "studentRegistration": reg,
            "studentVle": vle,
            "studentAssessment": pd.DataFrame(
                columns=["id_assessment", "id_student", "date_submitted", "score"]
            ),
            "assessments": pd.DataFrame(
                columns=["id_assessment", "code_module", "code_presentation", "date"]
            ),
            "courses": pd.DataFrame([{**key, "module_presentation_length": 260}]),
        }

    def test_cutoff_cohort_label_and_target_leakage(self):
        output, quality = build_snapshots(self.frames())
        self.assertEqual(set(output.id_student), {1, 3, 4})
        one = output.set_index("id_student").loc[1]
        self.assertEqual(one.vle_clicks_days_0_27, 5)
        self.assertEqual(one.vle_clicks_week_1, 2)
        self.assertEqual(one.vle_clicks_week_4, 3)
        self.assertEqual(one.target, 1)
        self.assertEqual(output.set_index("id_student").loc[3].target, 1)
        self.assertEqual(quality["excluded_future_or_prestart_vle_events"], 2)
        self.assertNotIn("final_result", output)
        self.assertNotIn("date_unregistration", output)
        self.assertNotIn("score", output)

    def test_future_injection_does_not_change_features(self):
        frames = self.frames()
        before, _ = build_snapshots(frames)
        frames["studentVle"] = pd.concat(
            [
                frames["studentVle"],
                pd.DataFrame(
                    [
                        {
                            "id_student": 1,
                            "code_module": "AAA",
                            "code_presentation": "2014J",
                            "date": 100,
                            "sum_click": 1000000,
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )
        after, _ = build_snapshots(frames)
        pd.testing.assert_frame_equal(before, after)
        frames["studentAssessment"] = pd.DataFrame(
            [{"id_assessment": 99, "id_student": 1, "date_submitted": 28, "score": 100}]
        )
        after_score, _ = build_snapshots(frames)
        pd.testing.assert_frame_equal(before, after_score)
        frames["studentInfo"].loc[frames["studentInfo"].id_student.eq(1), "final_result"] = "Pass"
        changed_target, _ = build_snapshots(frames)
        feature_columns = [column for column in before.columns if column != "target"]
        pd.testing.assert_frame_equal(before[feature_columns], changed_target[feature_columns])

    def test_prepare_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = Path(temp) / "raw"
            raw.mkdir()
            for name, frame in self.frames().items():
                frame.to_csv(raw / f"{name}.csv", index=False)
            loaded, manifest = load_oulad(raw)
            self.assertEqual(len(loaded), 6)
            self.assertEqual(len(manifest["files"]), 6)
            csv, path = prepare(raw, Path(temp) / "processed")
            self.assertTrue(csv.is_file() and path.is_file())


if __name__ == "__main__":
    unittest.main()
