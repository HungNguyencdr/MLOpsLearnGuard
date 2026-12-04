"""Export real, provenance-checked OULAD predictions from Docker PostgreSQL."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from learnguard.contracts import CUTOFF_DAY, FEATURE_SCHEMA_VERSION, FEATURES


def _selection_query(per_band: int, seed: int) -> str:
    if per_band < 1:
        raise ValueError("per-band must be at least 1")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", FEATURE_SCHEMA_VERSION):
        raise ValueError("feature schema version is not safe for SQL interpolation")

    schema = FEATURE_SCHEMA_VERSION.replace("'", "''")
    return f"""
WITH latest_run AS (
    SELECT run_id, model_version, feature_schema_version, cutoff_day,
           dataset_version, source_dataset_sha256
    FROM prediction_runs
    WHERE feature_schema_version = '{schema}'
      AND cutoff_day = {CUTOFF_DAY}
    ORDER BY created_at DESC, run_id DESC
    LIMIT 1
),
eligible AS (
    SELECT
        r.prediction_id,
        r.run_id,
        r.snapshot_id,
        r.payload_json::jsonb AS prediction,
        fs.features_json::jsonb AS features,
        fs.student_key_json::jsonb AS snapshot_student_key,
        pr.model_version,
        pr.feature_schema_version,
        pr.dataset_version,
        pr.source_dataset_sha256,
        COALESCE((
            SELECT jsonb_agg(rf.payload_json::jsonb ORDER BY rf.evidence_id)
            FROM risk_factors rf
            WHERE rf.prediction_id = r.prediction_id
        ), '[]'::jsonb) AS db_evidence,
        r.payload_json::jsonb->'student_key'->>'id_student' AS student_id,
        (r.payload_json::jsonb->>'risk_score')::double precision AS risk_score,
        (r.payload_json::jsonb->>'threshold')::double precision AS threshold,
        row_number() OVER (
            PARTITION BY r.payload_json::jsonb->'student_key'->>'id_student'
            ORDER BY md5(r.prediction_id || ':{seed}')
        ) AS enrollment_rank
    FROM risk_predictions r
    JOIN latest_run pr ON pr.run_id = r.run_id
    JOIN feature_snapshots fs ON fs.snapshot_id = r.snapshot_id
    WHERE r.status = 'READY'
      AND r.is_demo = false
      AND fs.schema_version = '{schema}'
      AND fs.cutoff_day = {CUTOFF_DAY}
      AND fs.student_key_json::jsonb = r.payload_json::jsonb->'student_key'
      AND fs.features_json IS NOT NULL
      AND (SELECT count(*) FROM jsonb_object_keys(fs.features_json::jsonb)) = {len(FEATURES)}
      AND NOT EXISTS (
          SELECT 1
          FROM jsonb_each(fs.features_json::jsonb) AS feature(key, value)
          WHERE feature.value = 'null'::jsonb
      )
      AND r.payload_json::jsonb->>'prediction_id' = r.prediction_id
      AND r.payload_json::jsonb->>'feature_snapshot_id' = r.snapshot_id
      AND r.payload_json::jsonb->>'model_version' = pr.model_version
      AND r.payload_json::jsonb->>'cutoff_day' = '{CUTOFF_DAY}'
      AND r.payload_json::jsonb->>'risk_score' IS NOT NULL
      AND r.payload_json::jsonb->>'threshold' IS NOT NULL
      AND jsonb_typeof(r.payload_json::jsonb->'risk_factors') = 'array'
      AND jsonb_array_length(r.payload_json::jsonb->'risk_factors') > 0
      AND (
          SELECT count(*)
          FROM risk_factors rf
          WHERE rf.prediction_id = r.prediction_id
      ) = jsonb_array_length(r.payload_json::jsonb->'risk_factors')
      AND NOT EXISTS (
          SELECT 1
          FROM risk_factors rf
          WHERE rf.prediction_id = r.prediction_id
            AND NOT EXISTS (
                SELECT 1
                FROM jsonb_array_elements(
                    r.payload_json::jsonb->'risk_factors'
                ) AS embedded(item)
                WHERE embedded.item->>'evidence_id' = rf.evidence_id
                  AND embedded.item = rf.payload_json::jsonb
            )
      )
      AND NOT EXISTS (
          SELECT 1
          FROM risk_factors rf
          WHERE rf.prediction_id = r.prediction_id
            AND (
                rf.payload_json::jsonb->'source_refs'
                    IS DISTINCT FROM jsonb_build_array(r.snapshot_id)
                OR fs.features_json::jsonb->(
                    rf.payload_json::jsonb->>'feature'
                ) IS DISTINCT FROM rf.payload_json::jsonb->'observed_value'
            )
      )
),
one_per_student AS (
    SELECT *
    FROM eligible
    WHERE enrollment_rank = 1
      AND risk_score <> threshold
),
banded AS (
    SELECT *,
        CASE WHEN risk_score > threshold
             THEN 'above_threshold'
             ELSE 'below_threshold'
        END AS risk_band
    FROM one_per_student
),
ranked AS (
    SELECT *,
        row_number() OVER (
            PARTITION BY risk_band
            ORDER BY md5(student_id || ':sample:' || '{seed}')
        ) AS sample_rank
    FROM banded
),
counts AS (
    SELECT
        count(*) FILTER (WHERE risk_band = 'above_threshold') AS above_threshold,
        count(*) FILTER (WHERE risk_band = 'below_threshold') AS below_threshold
    FROM banded
),
selected AS (
    SELECT *
    FROM ranked
    WHERE sample_rank <= {per_band}
)
SELECT jsonb_build_object(
    'run', (
        SELECT jsonb_build_object(
            'run_id', run_id,
            'model_version', model_version,
            'feature_schema_version', feature_schema_version,
            'cutoff_day', cutoff_day,
            'dataset_version', dataset_version,
            'source_dataset_sha256', source_dataset_sha256
        )
        FROM latest_run
    ),
    'eligible_counts', (
        SELECT jsonb_build_object(
            'above_threshold', above_threshold,
            'below_threshold', below_threshold
        )
        FROM counts
    ),
    'students', COALESCE((
        SELECT jsonb_agg(
            jsonb_build_object(
                'risk_band', risk_band,
                'prediction', prediction || jsonb_build_object(
                    'features', features,
                    'feature_snapshot_id', snapshot_id
                ),
                'source', jsonb_build_object(
                    'run_id', run_id,
                    'snapshot_id', snapshot_id,
                    'feature_schema_version', feature_schema_version,
                    'dataset_version', dataset_version,
                    'source_dataset_sha256', source_dataset_sha256,
                    'snapshot_student_key', snapshot_student_key
                ),
                '_db_evidence', db_evidence
            )
            ORDER BY risk_band, sample_rank
        )
        FROM selected
    ), '[]'::jsonb)
)::text;
"""


def _verify_record(record: dict[str, Any], case_id: str) -> dict[str, Any]:
    prediction = record.get("prediction")
    source = record.get("source")
    if not isinstance(prediction, dict) or not isinstance(source, dict):
        raise TypeError(f"{case_id}: prediction and source metadata must be objects")

    student_key = prediction.get("student_key")
    if not isinstance(student_key, dict) or not all(
        isinstance(student_key.get(key), str) and student_key[key]
        for key in ("id_student", "code_module", "code_presentation")
    ):
        raise ValueError(f"{case_id}: invalid student key in Docker prediction")
    if source.get("snapshot_student_key") != student_key:
        raise ValueError(f"{case_id}: snapshot and prediction student keys differ")
    if source.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
        raise ValueError(f"{case_id}: feature schema version mismatch")
    if source.get("snapshot_id") != prediction.get("feature_snapshot_id"):
        raise ValueError(f"{case_id}: snapshot ID mismatch")

    features = prediction.get("features")
    if not isinstance(features, dict) or set(features) != set(FEATURES):
        raise ValueError(f"{case_id}: snapshot does not contain the expected features")
    if any(value is None for value in features.values()):
        raise ValueError(f"{case_id}: snapshot contains a null feature")

    score = prediction.get("risk_score")
    threshold = prediction.get("threshold")
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
        or isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
        or not math.isfinite(threshold)
        or not 0 <= score <= 1
        or not 0 <= threshold <= 1
    ):
        raise ValueError(f"{case_id}: invalid risk score or threshold")
    expected_band = "above_threshold" if score > threshold else "below_threshold"
    if score == threshold or record.get("risk_band") != expected_band:
        raise ValueError(f"{case_id}: risk band does not strictly match score/threshold")
    if prediction.get("status") != "READY" or prediction.get("cutoff_day") != CUTOFF_DAY:
        raise ValueError(f"{case_id}: prediction is not READY at the expected cutoff")

    embedded = prediction.get("risk_factors")
    persisted = record.pop("_db_evidence", None)
    if not isinstance(embedded, list) or not embedded or not isinstance(persisted, list):
        raise ValueError(f"{case_id}: prediction evidence is missing")
    embedded_by_id = {
        item.get("evidence_id"): item
        for item in embedded
        if isinstance(item, dict) and isinstance(item.get("evidence_id"), str)
    }
    persisted_by_id = {
        item.get("evidence_id"): item
        for item in persisted
        if isinstance(item, dict) and isinstance(item.get("evidence_id"), str)
    }
    if len(embedded_by_id) != len(embedded) or embedded_by_id != persisted_by_id:
        raise ValueError(f"{case_id}: persisted evidence differs from prediction evidence")
    for factor in embedded:
        feature = factor.get("feature")
        if (
            feature not in features
            or factor.get("observed_value") != features[feature]
            or factor.get("source_refs") != [source["snapshot_id"]]
        ):
            raise ValueError(f"{case_id}: evidence does not match the stored snapshot")

    source.pop("snapshot_student_key")
    return {
        "case_id": case_id,
        "risk_band": expected_band,
        "student_key": student_key,
        "prediction": prediction,
        "source": source,
    }


def _export_records(
    query_result: dict[str, Any], per_band: int
) -> list[dict[str, Any]]:
    run = query_result.get("run")
    counts = query_result.get("eligible_counts")
    records = query_result.get("students")
    if not isinstance(run, dict) or not isinstance(counts, dict) or not isinstance(records, list):
        raise TypeError("Docker query returned an invalid prediction run result")
    for band in ("above_threshold", "below_threshold"):
        if counts.get(band, 0) < per_band:
            raise RuntimeError(
                f"only {counts.get(band, 0)} eligible distinct students are "
                f"{band.replace('_', ' ')}; need {per_band}"
            )
    expected_count = 2 * per_band
    if len(records) != expected_count:
        raise RuntimeError(
            f"Docker query returned {len(records)} students; expected {expected_count}"
        )

    band_numbers = {"above_threshold": 0, "below_threshold": 0}
    seen_students: set[str] = set()
    verified = []
    for record in tqdm(records, desc="Verifying Docker OULAD records", unit="student"):
        band = record.get("risk_band")
        if band not in band_numbers:
            raise ValueError("Docker query returned an unknown risk band")
        band_numbers[band] += 1
        case_id = f"{'above' if band == 'above_threshold' else 'below'}-{band_numbers[band]:03d}"
        item = _verify_record(record, case_id)
        student_id = item["student_key"]["id_student"]
        if student_id in seen_students:
            raise ValueError("Docker query selected the same student more than once")
        seen_students.add(student_id)
        verified.append(item)

    if band_numbers != {
        "above_threshold": per_band,
        "below_threshold": per_band,
    }:
        raise RuntimeError(f"unexpected selected counts: {band_numbers}")
    return verified


def _read_from_docker(database: str, per_band: int, seed: int) -> dict[str, Any]:
    if shutil.which("docker") is None:
        raise RuntimeError("Docker CLI was not found; start Docker Desktop and retry")
    command = [
        "docker",
        "compose",
        "exec",
        "-T",
        "postgres",
        "psql",
        "-X",
        "-qAt",
        "-U",
        "learnguard_migrator",
        "-d",
        database,
        "-c",
        _selection_query(per_band, seed),
    ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
        timeout=180,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or "Docker PostgreSQL query failed"
        raise RuntimeError(detail)
    output = result.stdout.strip()
    if not output:
        raise RuntimeError("Docker PostgreSQL returned no prediction data")
    try:
        payload = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Docker PostgreSQL returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise TypeError("Docker PostgreSQL result must be a JSON object")
    return payload


def main() -> None:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(
        description="Extract 50+50 real student predictions from Docker PostgreSQL."
    )
    parser.add_argument("--per-band", type=int, default=5)
    parser.add_argument("--seed", type=int, default=27)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "LLM_REP" / "random_students_oulad.json",
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    database = os.getenv("LEARNGUARD_POSTGRES_DB")
    if not database:
        parser.error("LEARNGUARD_POSTGRES_DB must be set in .env")
    if args.per_band < 1:
        parser.error("--per-band must be at least 1")

    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    if output_path.exists() and not args.overwrite:
        parser.error(f"{output_path} already exists; pass --overwrite to replace it")

    query_result = _read_from_docker(database, args.per_band, args.seed)
    students = _export_records(query_result, args.per_band)
    payload = {
        "source": "Docker PostgreSQL OULAD prediction run",
        "real_student_records": True,
        "run": query_result["run"],
        "eligible_distinct_student_counts": query_result["eligible_counts"],
        "selected_per_band": args.per_band,
        "seed": args.seed,
        "risk_band_rule": "strictly risk_score > threshold or risk_score < threshold",
        "students": students,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(f"Extracted {len(students)} real Docker records to {output_path}")


if __name__ == "__main__":
    main()
