"""Operational CLI. Training and batch inference never run inside HTTP requests."""

from __future__ import annotations

import argparse
import json
import math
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
from .db import connect, init_db, insert_predictions
from .ml import predict_rows, train


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="LearnGuard operations")
    parser.add_argument(
        "command", choices=["init-db", "seed-demo", "prepare", "train", "batch-predict", "serve"]
    )
    parser.add_argument("--raw-dir", default="data/raw")
    parser.add_argument("--processed-dir", default="data/processed")
    parser.add_argument("--snapshot-csv", default="data/processed/features_day27.csv")
    parser.add_argument("--artifact-dir", default="artifacts/models")
    parser.add_argument("--manifest")
    parser.add_argument("--idempotency-key")
    args = parser.parse_args()
    db_path = os.getenv("LEARNGUARD_DB", "learnguard.db")
    if args.command == "init-db":
        init_db(db_path)
        print(f"Initialized {db_path}")
    elif args.command == "prepare":
        csv, manifest = prepare(args.raw_dir, args.processed_dir)
        print(f"Snapshots: {csv}\nManifest: {manifest}")
    elif args.command == "train":
        path = train(args.snapshot_csv, args.artifact_dir)
        print(f"Model manifest: {path}")
    elif args.command == "batch-predict":
        if not args.manifest:
            parser.error("--manifest required for batch-predict")
        init_db(db_path)
        frame = pd.read_csv(args.snapshot_csv, dtype={"id_student": str})
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        predictions = predict_rows(frame, args.manifest)
        snapshots = {}
        for _, row in frame.iterrows():
            values = {}
            for name in FEATURES:
                try:
                    number = float(row[name])
                    values[name] = int(number) if math.isfinite(number) else None
                except (TypeError, ValueError):
                    values[name] = None
            snapshots[str(row.snapshot_id)] = values
        key = args.idempotency_key or f"{manifest['model_version']}:{manifest['dataset_sha256']}"
        with connect(db_path) as db:
            inserted = insert_predictions(
                db,
                predictions,
                manifest,
                f"run-{uuid4().hex[:20]}",
                key,
                uuid4().hex,
                snapshots=snapshots,
            )
        print(f"{'Imported' if inserted else 'Already imported'} {len(predictions)} predictions")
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
                    "vle_clicks_days_0_27",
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
