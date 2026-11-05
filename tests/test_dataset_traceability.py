import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from learnguard.contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    RiskFactor,
    RiskPrediction,
    StudentKey,
)
from learnguard.data import (
    build_snapshots,
    canonical_row_json,
    dataset_fingerprint,
    dataset_version,
    digest_stored_rows,
    load_oulad,
    prepare,
)
from learnguard.db import connect, init_db, insert_predictions
from learnguard.ml import model_manifest


def fixture_frames() -> dict[str, pd.DataFrame]:
    key = {"code_module": "AAA", "code_presentation": "2014J"}
    info = pd.DataFrame(
        [
            {
                **key,
                "id_student": student,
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
            for student, result in [(1, "Fail"), (2, "Pass")]
        ]
    )
    registration = pd.DataFrame(
        [
            {**key, "id_student": student, "date_registration": -2, "date_unregistration": None}
            for student in (1, 2)
        ]
    )
    return {
        "studentInfo": info,
        "studentRegistration": registration,
        "studentVle": pd.DataFrame(
            [
                {**key, "id_student": 1, "id_site": 10, "date": 3, "sum_click": 5},
                {**key, "id_student": 2, "id_site": 10, "date": 4, "sum_click": 2},
            ]
        ),
        "vle": pd.DataFrame([{"id_site": 10, "activity_type": "forumng"}]),
        "studentAssessment": pd.DataFrame(
            [
                {"id_assessment": 5, "id_student": 1, "date_submitted": 10, "score": 70},
            ]
        ),
        "assessments": pd.DataFrame(
            [{**key, "id_assessment": 5, "date": 12, "assessment_type": "TMA"}]
        ),
    }


def write_raw(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for name, frame in fixture_frames().items():
        frame.to_csv(directory / f"{name}.csv", index=False)
    return directory


def trace_manifest() -> dict:
    return {
        "source_dataset_version": "oulad-0123456789abcdef",
        "source_dataset_sha256": "a" * 64,
        "source_imported_at": "2026-11-05T00:00:00+00:00",
        "source_storage": "postgresql",
        "source_content_verified": True,
        "source_fingerprint": "a" * 64,
        "files": {"studentInfo.csv": {"sha256": "b" * 64, "rows": 2}},
    }


class DatasetIdentityTests(unittest.TestCase):
    def test_raw_and_manifest_share_one_dataset_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = write_raw(Path(temp) / "raw")
            _, loaded = load_oulad(raw)
            checksums = {
                name: details["sha256"] for name, details in loaded["files"].items()
            }
            fingerprint = dataset_fingerprint(checksums)
            self.assertEqual(loaded["dataset_sha256"], fingerprint)
            self.assertEqual(loaded["dataset_version"], dataset_version(fingerprint))

            csv, manifest_path = prepare(raw, Path(temp) / "processed")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["source_fingerprint"], fingerprint)
            self.assertEqual(manifest["source_dataset_sha256"], fingerprint)
            self.assertEqual(manifest["source_dataset_version"], dataset_version(fingerprint))
            self.assertFalse(manifest["source_content_verified"])
            self.assertFalse(manifest["assessment_score_availability_verified"])
            self.assertEqual(manifest["output_sha256"], hashlib.sha256(csv.read_bytes()).hexdigest())
            self.assertEqual(manifest["cutoff_day"], CUTOFF_DAY)

            # Snapshot ids must be stable across repeated prepares of the same files.
            first = pd.read_csv(csv)
            prepare(raw, Path(temp) / "processed", dataset_version=None)
            pd.testing.assert_frame_equal(first, pd.read_csv(csv))

    def test_content_digest_ignores_key_order_and_detects_changes(self):
        first = {"id_student": "1", "score": "70"}
        reordered = {"score": "70", "id_student": "1"}
        self.assertEqual(canonical_row_json(first), canonical_row_json(reordered))
        count, digest = digest_stored_rows([(1, first), (2, reordered)], "studentAssessment")
        self.assertEqual(count, 2)
        self.assertEqual(
            digest_stored_rows([(1, reordered), (2, first)], "studentAssessment")[1], digest
        )
        changed_count, changed = digest_stored_rows([(1, first), (2, {"score": "71"})], "t")
        self.assertEqual(changed_count, 2)
        self.assertNotEqual(changed, digest)
        with self.assertRaisesRegex(ValueError, "contiguous"):
            digest_stored_rows([(2, first)], "t")

    def test_snapshot_id_changes_with_dataset_fingerprint(self):
        first, _ = build_snapshots(fixture_frames(), "dataset-a")
        second, _ = build_snapshots(fixture_frames(), "dataset-b")
        self.assertTrue(set(first.snapshot_id).isdisjoint(second.snapshot_id))


class PredictionTraceTests(unittest.TestCase):
    def prediction(self) -> RiskPrediction:
        return RiskPrediction(
            prediction_id="pred-trace",
            student_key=StudentKey("1", "AAA", "2014J"),
            cutoff_day=CUTOFF_DAY,
            status="READY",
            model_version=model_manifest("lgb", "c" * 64)["model_version"],
            feature_snapshot_id="snap-trace",
            risk_score=0.6,
            threshold=0.4,
            predicted_label=1,
            risk_factors=[RiskFactor("vle_total_clicks", 5, 0.1, "ev-trace")],
        )

    def test_run_records_dataset_model_schema_and_cutoff(self):
        prediction = self.prediction()
        manifest = model_manifest("lgb", "c" * 64, trace_manifest(), "d" * 64)
        self.assertEqual(manifest["source_dataset_version"], "oulad-0123456789abcdef")
        self.assertEqual(manifest["source_dataset_sha256"], "a" * 64)
        self.assertTrue(manifest["source_manifest_verified"])
        self.assertEqual(manifest["feature_schema_version"], FEATURE_SCHEMA_VERSION)
        self.assertEqual(manifest["cutoff_day"], CUTOFF_DAY)

        with tempfile.TemporaryDirectory() as temp:
            db_path = Path(temp) / "system.db"
            init_db(db_path)
            with connect(db_path) as db:
                self.assertTrue(
                    insert_predictions(
                        db,
                        [prediction],
                        manifest,
                        "run-trace",
                        "trace-key",
                        "request-trace",
                        started_at="2026-11-05T10:00:00+00:00",
                        snapshots={"snap-trace": {"vle_total_clicks": 5}},
                    )
                )
                run = db.execute(
                    "SELECT model_version, dataset_sha256, dataset_version, "
                    "source_dataset_sha256, feature_schema_version, cutoff_day, created_at "
                    "FROM prediction_runs WHERE run_id=?",
                    ("run-trace",),
                ).fetchone()
                self.assertEqual(run["dataset_version"], "oulad-0123456789abcdef")
                self.assertEqual(run["source_dataset_sha256"], "a" * 64)
                self.assertEqual(run["feature_schema_version"], FEATURE_SCHEMA_VERSION)
                self.assertEqual(run["cutoff_day"], CUTOFF_DAY)
                self.assertEqual(run["created_at"], "2026-11-05T10:00:00+00:00")
                snapshot = db.execute(
                    "SELECT dataset_version, schema_version FROM feature_snapshots "
                    "WHERE snapshot_id=?",
                    ("snap-trace",),
                ).fetchone()
                self.assertEqual(snapshot["dataset_version"], "oulad-0123456789abcdef")
                self.assertEqual(snapshot["schema_version"], FEATURE_SCHEMA_VERSION)

                # A different key for the same model/Csv/schema must not duplicate.
                self.assertFalse(
                    insert_predictions(
                        db,
                        [prediction],
                        manifest,
                        "run-trace-2",
                        "trace-key-2",
                        "request-trace-2",
                    )
                )
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM prediction_runs").fetchone()[0], 1
                )
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM risk_predictions").fetchone()[0], 1
                )

    def test_idempotency_key_rejects_a_different_source_dataset(self):
        manifest = model_manifest("lgb", "c" * 64, trace_manifest())
        other = model_manifest("lgb", "c" * 64, {**trace_manifest(), "source_dataset_sha256": "e" * 64})
        with tempfile.TemporaryDirectory() as temp:
            db_path = Path(temp) / "system.db"
            init_db(db_path)
            with connect(db_path) as db:
                self.assertTrue(
                    insert_predictions(db, [], manifest, "run-1", "key-1", "request-1")
                )
                with self.assertRaisesRegex(ValueError, "source dataset files"):
                    insert_predictions(db, [], other, "run-2", "key-1", "request-2")


if __name__ == "__main__":
    unittest.main()
