"""Operational CLI. Training and batch inference never run inside HTTP requests."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import pandas as pd
from dotenv import load_dotenv

from .contracts import (
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    RiskFactor,
    RiskPrediction,
    StudentKey,
)
from .data import prepare
from .db import connect, init_db, insert_predictions, set_oidc_subject_active, utc_now
from .ml import model_manifest, predict_rows
from .pretrained import pretrained_manifest, score_pretrained_models


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="LearnGuard operations")
    parser.add_argument(
        "command",
        choices=[
            "init-db",
            "seed-demo",
            "prepare",
            "batch-predict",
            "inspect-pretrained",
            "score-pretrained",
            "set-oidc-user-active",
            "migrate",
            "import-oulad",
            "migrate-sqlite-to-postgres",
            "serve",
        ],
    )
    parser.add_argument("--raw-dir", default="data/raw")
    parser.add_argument("--processed-dir", default="data/processed")
    parser.add_argument("--snapshot-csv", default="data/processed/features_day27.csv")
    parser.add_argument("--dataset-version", help="pinned OULAD dataset version for prepare")
    parser.add_argument("--dataset-sha256", help="pinned OULAD dataset checksum for prepare")
    parser.add_argument(
        "--allow-unverified-source",
        action="store_true",
        help="allow batch-predict without a verified data_manifest.json next to the snapshot",
    )
    parser.add_argument("--idempotency-key")
    parser.add_argument("--features-csv", help="33-feature CSV for standalone scoring")
    parser.add_argument("--output-csv", help="new output CSV for standalone scores")
    parser.add_argument("--subject", help="OIDC subject to activate/deactivate")
    parser.add_argument("--active", choices=["true", "false"])
    parser.add_argument("--sqlite-db", help="existing SQLite System DB to copy into PostgreSQL")
    parser.add_argument("--model", choices=["lgb", "lr", "rf", "xgb", "all", "both"], default=None)
    args = parser.parse_args()
    db_path = os.getenv("LEARNGUARD_DATABASE_URL") or os.getenv("LEARNGUARD_DB", "learnguard.db")
    if args.command == "migrate":
        from alembic import command
        from alembic.config import Config

        command.upgrade(Config("alembic.ini"), "head")
        print("PostgreSQL schema migrated to head")
    elif args.command == "import-oulad":
        if not db_path.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
            parser.error("import-oulad requires LEARNGUARD_DATABASE_URL to point to PostgreSQL")
        from .postgres_data import import_oulad_source

        result = import_oulad_source(
            args.raw_dir,
            db_path.replace("postgres://", "postgresql+psycopg://", 1).replace(
                "postgresql://", "postgresql+psycopg://", 1
            ),
        )
        print(json.dumps(result, sort_keys=True))
    elif args.command == "migrate-sqlite-to-postgres":
        if not args.sqlite_db:
            parser.error("migrate-sqlite-to-postgres requires --sqlite-db")
        if not db_path.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
            parser.error(
                "migrate-sqlite-to-postgres requires LEARNGUARD_DATABASE_URL to point to PostgreSQL"
            )
        from .migration import migrate_sqlite_to_postgres

        result = migrate_sqlite_to_postgres(
            args.sqlite_db,
            db_path.replace("postgres://", "postgresql+psycopg://", 1).replace(
                "postgresql://", "postgresql+psycopg://", 1
            ),
        )
        print(json.dumps(result, sort_keys=True))
    elif args.command == "init-db":
        init_db(db_path)
        print(f"Initialized {db_path}")
    elif args.command == "set-oidc-user-active":
        if not args.subject or not args.active:
            parser.error("set-oidc-user-active requires --subject and --active true|false")
        init_db(db_path)
        with connect(db_path) as db:
            set_oidc_subject_active(db, args.subject, args.active == "true")
        print(f"OIDC subject status updated active={args.active}")
    elif args.command == "prepare":
        postgres_url = (
            db_path
            if db_path.startswith(("postgres://", "postgresql://", "postgresql+psycopg://"))
            else None
        )
        if (args.dataset_version or args.dataset_sha256) and not postgres_url:
            parser.error("pinned dataset selection requires LEARNGUARD_DATABASE_URL (PostgreSQL)")
        csv, manifest = prepare(
            args.raw_dir,
            args.processed_dir,
            database_url=postgres_url,
            dataset_version=args.dataset_version,
            dataset_sha256=args.dataset_sha256,
        )
        print(f"Snapshots: {csv}\nManifest: {manifest}")
    elif args.command == "inspect-pretrained":
        print(json.dumps(pretrained_manifest(), indent=2))
    elif args.command == "score-pretrained":
        if not args.features_csv or not args.output_csv:
            parser.error("score-pretrained requires --features-csv and --output-csv")
        source, output = Path(args.features_csv), Path(args.output_csv)
        if source.resolve() == output.resolve() or output.exists():
            parser.error("output CSV must be a new file different from the input")
        frame = pd.read_csv(source, dtype={"id_student": str, "snapshot_id": str})
        names = ("lgb", "lr", "rf", "xgb") if args.model in (None, "all", "both") else (args.model,)
        scores = score_pretrained_models(frame, names)
        output.parent.mkdir(parents=True, exist_ok=True)
        scores.to_csv(output, index=False)
        registry = pretrained_manifest()
        report = {
            "feature_schema": registry["feature_schema"],
            "runtime_sklearn_version": registry["runtime_sklearn_version"],
            "training_cutoff_verified": registry["training_cutoff_verified"],
            "target_semantics_verified": registry["target_semantics_verified"],
            "thresholds": registry["thresholds"],
            "models": {name: registry["models"][name] for name in names},
            "input_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "rows": len(scores),
        }
        report_path = output.with_suffix(output.suffix + ".manifest.json")
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Scores: {output}\nManifest: {report_path}")
    elif args.command == "batch-predict":
        if args.model in ("both", "all"):
            parser.error("batch-predict accepts one model: lgb, lr, rf, or xgb")
        init_db(db_path)
        run_started_at = utc_now()
        frame = pd.read_csv(args.snapshot_csv, dtype={"id_student": str})
        model_name = args.model or "lgb"
        snapshot_path = Path(args.snapshot_csv)
        dataset_sha256 = hashlib.sha256(snapshot_path.read_bytes()).hexdigest()
        source_manifest = None
        data_manifest_sha256 = None
        source_manifest_path = snapshot_path.with_name("data_manifest.json")
        if source_manifest_path.is_file():
            source_bytes = source_manifest_path.read_bytes()
            candidate = json.loads(source_bytes)
            if candidate.get("output_sha256") == dataset_sha256:
                source_manifest = candidate
                data_manifest_sha256 = hashlib.sha256(source_bytes).hexdigest()
            elif not args.allow_unverified_source:
                parser.error("data_manifest.json does not match the snapshot CSV; rerun prepare")
        if source_manifest is None and not args.allow_unverified_source:
            parser.error(
                "batch-predict requires data_manifest.json next to the snapshot; "
                "run prepare first or pass --allow-unverified-source"
            )
        manifest = model_manifest(model_name, dataset_sha256, source_manifest, data_manifest_sha256)
        manifest["run_started_at"] = run_started_at
        predictions = predict_rows(frame, model_name)
        snapshots = {}
        for _, row in frame.iterrows():
            values = {}
            for name in FEATURES:
                value = row[name]
                values[name] = (
                    None if pd.isna(value) else value.item() if hasattr(value, "item") else value
                )
            snapshots[str(row.snapshot_id)] = values
        key = args.idempotency_key or (
            f"{manifest['model_version']}:{FEATURE_SCHEMA_VERSION}:{dataset_sha256}"
        )
        run_id = f"run-{uuid4().hex[:20]}"
        with connect(db_path) as db:
            inserted = insert_predictions(
                db,
                predictions,
                manifest,
                run_id,
                key,
                uuid4().hex,
                snapshots=snapshots,
                started_at=run_started_at,
            )
        trace = manifest.get("source_dataset_version") or "unpinned"
        print(
            f"{'Imported' if inserted else 'Already imported'} {len(predictions)} predictions; "
            f"run={run_id if inserted else 'existing'}; dataset={trace}"
        )
    elif args.command == "seed-demo":
        init_db(db_path)
        key = StudentKey("synthetic-001", "DEMO", "2026J")
        prediction = RiskPrediction(
            prediction_id="pred-synthetic-demo-001",
            student_key=key,
            cutoff_day=CUTOFF_DAY,
            status="READY",
            risk_score=0.73,
            predicted_label=1,
            threshold=0.55,
            model_version="SYNTHETIC-DEMO-NO-MODEL",
            feature_snapshot_id="snap-synthetic-demo-001",
            risk_factors=[
                RiskFactor(
                    "vle_total_clicks",
                    12,
                    0.18,
                    "ev-synthetic-demo-001",
                    ["snap-synthetic-demo-001"],
                )
            ],
            limitations=["Dữ liệu giả để kiểm tra giao diện; không phải kết quả ML thật."],
            is_demo=True,
        )
        manifest = {
            "model_version": prediction.model_version,
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "artifact": None,
            "demo_only": True,
        }
        with connect(db_path) as db:
            inserted = insert_predictions(
                db,
                [prediction],
                manifest,
                "run-synthetic-demo-001",
                "seed-synthetic-demo-v1",
                uuid4().hex,
            )
        print("Synthetic demo inserted" if inserted else "Synthetic demo already exists")
    elif args.command == "serve":
        from .api import create_app

        create_app().run(
            host=os.getenv("LEARNGUARD_HOST", "127.0.0.1"),
            port=int(os.getenv("LEARNGUARD_PORT", "5000")),
        )


if __name__ == "__main__":
    main()
