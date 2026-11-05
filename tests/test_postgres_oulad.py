"""PostgreSQL integration checks for verified OULAD import and readback.

Run with ``LEARNGUARD_TEST_POSTGRES_URL`` pointing at a disposable database:
Alembic migrations are applied and test datasets use unique content, so the
database accumulates one import per test run and is never reused as evidence.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

import pandas as pd
from sqlalchemy import create_engine, text

from learnguard.data import load_oulad_postgres, prepare
from learnguard.postgres_data import import_oulad_source

URL = os.environ.get("LEARNGUARD_TEST_POSTGRES_URL")


def fixture_frames(token: str) -> dict[str, pd.DataFrame]:
    key = {"code_module": "AAA", "code_presentation": "2014J"}
    return {
        "studentInfo": pd.DataFrame(
            [
                {
                    **key,
                    "id_student": student,
                    "gender": "F",
                    "region": f"East Anglian Region {token}",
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
        ),
        "studentRegistration": pd.DataFrame(
            [
                {
                    **key,
                    "id_student": student,
                    "date_registration": -2,
                    "date_unregistration": None,
                }
                for student in (1, 2)
            ]
        ),
        "studentVle": pd.DataFrame(
            [
                {**key, "id_student": 1, "id_site": 10, "date": 3, "sum_click": 5},
                {**key, "id_student": 2, "id_site": 10, "date": 4, "sum_click": 2},
            ]
        ),
        "vle": pd.DataFrame([{"id_site": 10, "activity_type": "forumng"}]),
        "studentAssessment": pd.DataFrame(
            [{"id_assessment": 5, "id_student": 1, "date_submitted": 10, "score": 70}]
        ),
        "assessments": pd.DataFrame(
            [{**key, "id_assessment": 5, "date": 12, "assessment_type": "TMA"}]
        ),
    }


@unittest.skipUnless(URL, "set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests")
class PostgresOuladTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alembic import command
        from alembic.config import Config

        os.environ.setdefault("LEARNGUARD_MIGRATION_DATABASE_URL", URL)
        config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
        command.upgrade(Config(str(config_path)), "head")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.frames = fixture_frames(uuid4().hex[:8])
        self.raw = self.root / "raw"
        self.raw.mkdir()
        for name, frame in self.frames.items():
            frame.to_csv(self.raw / f"{name}.csv", index=False)

    def tearDown(self):
        self.temp.cleanup()

    def _engine(self):
        return create_engine(URL, pool_pre_ping=True)

    def test_import_is_idempotent_and_readback_matches_the_dataset(self):
        first = import_oulad_source(self.raw, URL)
        self.assertFalse(first["already_imported"])
        self.assertEqual(first["row_count"], 9)
        self.assertEqual(len(first["dataset_sha256"]), 64)
        self.assertTrue(first["dataset_version"].startswith("oulad-"))

        second = import_oulad_source(self.raw, URL)
        self.assertTrue(second["already_imported"])
        self.assertEqual(second["rows_written"], 0)
        self.assertEqual(second["dataset_version"], first["dataset_version"])
        self.assertEqual(second["row_count"], first["row_count"])

        engine = self._engine()
        try:
            with engine.connect() as conn:
                stored = conn.execute(
                    text("SELECT COUNT(*) FROM oulad.source_rows WHERE dataset_sha256=:hash"),
                    {"hash": first["dataset_sha256"]},
                ).scalar_one()
                imports = conn.execute(
                    text(
                        "SELECT COUNT(*), MIN(dataset_version), MIN(content_sha256) "
                        "FROM oulad.imports WHERE dataset_sha256=:hash"
                    ),
                    {"hash": first["dataset_sha256"]},
                ).one()
            self.assertEqual(stored, first["row_count"])
            self.assertEqual(imports[0], 1)
            self.assertEqual(imports[1], first["dataset_version"])
            self.assertEqual(len(imports[2]), 64)
        finally:
            engine.dispose()

        loaded, manifest = load_oulad_postgres(URL, dataset_version=first["dataset_version"])
        self.assertEqual(manifest["dataset_sha256"], first["dataset_sha256"])
        self.assertEqual(manifest["dataset_version"], first["dataset_version"])
        self.assertTrue(manifest["storage_verified"])
        for name, frame in self.frames.items():
            # JSONB stores column order canonically; values and names must match.
            self.assertEqual(set(loaded[name].columns), set(frame.columns))
            pd.testing.assert_frame_equal(
                loaded[name].reindex(columns=frame.columns), frame, check_dtype=False
            )

        processed = self.root / "processed"
        csv_path, manifest_path = prepare(
            self.raw,
            processed,
            database_url=URL,
            dataset_version=first["dataset_version"],
        )
        data_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(data_manifest["source_dataset_version"], first["dataset_version"])
        self.assertEqual(data_manifest["source_dataset_sha256"], first["dataset_sha256"])
        self.assertTrue(data_manifest["source_content_verified"])
        self.assertFalse(data_manifest["assessment_score_availability_verified"])

        raw_csv, _ = prepare(self.raw, self.root / "processed-raw")
        self.assertEqual(Path(csv_path).read_bytes(), Path(raw_csv).read_bytes())

        self._assert_tampering_is_detected(first["dataset_sha256"])

    def _assert_tampering_is_detected(self, fingerprint: str) -> None:
        row_filter = "WHERE dataset_sha256=:hash AND source_table='studentInfo' AND row_number=1"
        engine = self._engine()
        try:
            with engine.connect() as conn:
                original = conn.execute(
                    text(f"SELECT payload::text FROM oulad.source_rows {row_filter}"),
                    {"hash": fingerprint},
                ).scalar_one()
            try:
                with engine.begin() as conn:
                    conn.execute(
                        text(
                            "UPDATE oulad.source_rows SET payload = payload || "
                            '\'{"region":"Tampered"}\'::jsonb ' + row_filter
                        ),
                        {"hash": fingerprint},
                    )
                with self.assertRaisesRegex(ValueError, "content checksum"):
                    load_oulad_postgres(URL, dataset_sha256=fingerprint)
            finally:
                with engine.begin() as conn:
                    conn.execute(
                        text(
                            "UPDATE oulad.source_rows SET payload=CAST(:payload AS jsonb) "
                            + row_filter
                        ),
                        {"hash": fingerprint, "payload": original},
                    )
        finally:
            engine.dispose()

        loaded, _ = load_oulad_postgres(URL, dataset_sha256=fingerprint)
        pd.testing.assert_frame_equal(
            loaded["studentInfo"].reindex(columns=self.frames["studentInfo"].columns),
            self.frames["studentInfo"],
            check_dtype=False,
        )


if __name__ == "__main__":
    unittest.main()
