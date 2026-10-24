"""SQLite store. Mutations and their audit events share one transaction."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .contracts import AdvisorBrief, RiskPrediction

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS model_versions (
  model_version TEXT PRIMARY KEY, manifest_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feature_snapshots (
  snapshot_id TEXT PRIMARY KEY, student_key_json TEXT NOT NULL, cutoff_day INTEGER NOT NULL,
  schema_version TEXT NOT NULL, features_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prediction_runs (
  run_id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL, model_version TEXT NOT NULL,
  created_at TEXT NOT NULL, record_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS risk_predictions (
  prediction_id TEXT PRIMARY KEY, run_id TEXT, cohort_id TEXT NOT NULL,
  snapshot_id TEXT NOT NULL, model_version TEXT NOT NULL, status TEXT NOT NULL,
  payload_json TEXT NOT NULL, is_demo INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_predictions_cohort ON risk_predictions(cohort_id);
CREATE TABLE IF NOT EXISTS risk_factors (
  evidence_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL, payload_json TEXT NOT NULL,
  FOREIGN KEY(prediction_id) REFERENCES risk_predictions(prediction_id)
);
CREATE TABLE IF NOT EXISTS advisor_briefs (
  brief_id TEXT PRIMARY KEY, prediction_id TEXT UNIQUE NOT NULL, status TEXT NOT NULL,
  version INTEGER NOT NULL, payload_json TEXT NOT NULL,
  FOREIGN KEY(prediction_id) REFERENCES risk_predictions(prediction_id)
);
CREATE TABLE IF NOT EXISTS advisor_reviews (
  review_id TEXT PRIMARY KEY, brief_id TEXT NOT NULL, base_version INTEGER NOT NULL,
  decision TEXT NOT NULL, actor_id TEXT NOT NULL, reason TEXT NOT NULL,
  edited_text TEXT, created_at TEXT NOT NULL,
  FOREIGN KEY(brief_id) REFERENCES advisor_briefs(brief_id)
);
CREATE TABLE IF NOT EXISTS case_decisions (
  decision_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL, disposition TEXT NOT NULL,
  actor_id TEXT NOT NULL, reason TEXT NOT NULL, action_owner TEXT, follow_up_day TEXT,
  created_at TEXT NOT NULL, FOREIGN KEY(prediction_id) REFERENCES risk_predictions(prediction_id)
);
CREATE TABLE IF NOT EXISTS interventions (
  intervention_id TEXT PRIMARY KEY, decision_id TEXT NOT NULL, action TEXT NOT NULL,
  status TEXT NOT NULL, owner TEXT NOT NULL, created_at TEXT NOT NULL,
  FOREIGN KEY(decision_id) REFERENCES case_decisions(decision_id)
);
CREATE TABLE IF NOT EXISTS follow_ups (
  follow_up_id TEXT PRIMARY KEY, intervention_id TEXT NOT NULL, note TEXT NOT NULL,
  created_at TEXT NOT NULL, FOREIGN KEY(intervention_id) REFERENCES interventions(intervention_id)
);
CREATE TABLE IF NOT EXISTS audit_events (
  event_id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, actor_id TEXT NOT NULL,
  actor_role TEXT NOT NULL, action TEXT NOT NULL, entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL, previous_status TEXT, new_status TEXT,
  model_version TEXT, prompt_version TEXT, request_id TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_events
BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_events
BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(path: str | Path):
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(path: str | Path) -> None:
    with connect(path) as db:
        db.executescript(SCHEMA)


def audit(
    db,
    *,
    actor_id: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    request_id: str,
    previous_status: str | None = None,
    new_status: str | None = None,
    model_version: str | None = None,
    prompt_version: str | None = None,
) -> None:
    db.execute(
        """INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            str(uuid4()),
            utc_now(),
            actor_id,
            actor_role,
            action,
            entity_type,
            entity_id,
            previous_status,
            new_status,
            model_version,
            prompt_version,
            request_id,
        ),
    )


def insert_predictions(
    db,
    predictions: list[RiskPrediction],
    manifest: dict,
    run_id: str,
    idempotency_key: str,
    request_id: str,
    snapshots: dict[str, dict] | None = None,
) -> bool:
    if db.execute(
        "SELECT 1 FROM prediction_runs WHERE idempotency_key=?", (idempotency_key,)
    ).fetchone():
        return False
    db.execute(
        "INSERT OR IGNORE INTO model_versions VALUES (?, ?)",
        (manifest["model_version"], json.dumps(manifest)),
    )
    db.execute(
        "INSERT INTO prediction_runs VALUES (?, ?, ?, ?, ?)",
        (run_id, idempotency_key, manifest["model_version"], utc_now(), len(predictions)),
    )
    for prediction in predictions:
        data = prediction.to_dict()
        cohort_id = (
            f"{prediction.student_key.code_module}|{prediction.student_key.code_presentation}"
        )
        db.execute(
            "INSERT OR IGNORE INTO feature_snapshots VALUES (?, ?, ?, ?, ?)",
            (
                prediction.feature_snapshot_id,
                json.dumps(data["student_key"]),
                prediction.cutoff_day,
                manifest["feature_schema_version"],
                json.dumps((snapshots or {}).get(prediction.feature_snapshot_id, {})),
            ),
        )
        db.execute(
            "INSERT INTO risk_predictions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                prediction.prediction_id,
                run_id,
                cohort_id,
                prediction.feature_snapshot_id,
                prediction.model_version,
                prediction.status,
                json.dumps(data),
                int(prediction.is_demo),
            ),
        )
        for factor in prediction.risk_factors:
            db.execute(
                "INSERT INTO risk_factors VALUES (?, ?, ?)",
                (factor.evidence_id, prediction.prediction_id, json.dumps(factor.__dict__)),
            )
        audit(
            db,
            actor_id="batch",
            actor_role="admin",
            action="prediction.created",
            entity_type="risk_prediction",
            entity_id=prediction.prediction_id,
            request_id=request_id,
            new_status=prediction.status,
            model_version=prediction.model_version,
        )
    return True


def get_prediction(db, prediction_id: str) -> dict | None:
    row = db.execute(
        "SELECT payload_json FROM risk_predictions WHERE prediction_id=?", (prediction_id,)
    ).fetchone()
    return json.loads(row[0]) if row else None


def list_predictions(db, cohort_id: str) -> list[dict]:
    rows = db.execute(
        "SELECT payload_json FROM risk_predictions WHERE cohort_id=?", (cohort_id,)
    ).fetchall()
    return sorted(
        (json.loads(row[0]) for row in rows),
        key=lambda item: item["risk_score"] if item["risk_score"] is not None else -1,
        reverse=True,
    )


def get_brief(db, prediction_id: str) -> dict | None:
    row = db.execute(
        "SELECT payload_json, version FROM advisor_briefs WHERE prediction_id=?", (prediction_id,)
    ).fetchone()
    if not row:
        return None
    brief = json.loads(row["payload_json"])
    brief["version"] = row["version"]
    review = db.execute(
        "SELECT decision, edited_text, actor_id, created_at FROM advisor_reviews "
        "WHERE brief_id=? ORDER BY created_at DESC LIMIT 1",
        (brief["brief_id"],),
    ).fetchone()
    revision = db.execute(
        "SELECT edited_text FROM advisor_reviews WHERE brief_id=? AND edited_text IS NOT NULL "
        "ORDER BY created_at DESC LIMIT 1",
        (brief["brief_id"],),
    ).fetchone()
    brief["latest_review"] = dict(review) if review else None
    brief["revised_text"] = revision[0] if revision else None
    return brief


def insert_brief(
    db, brief: AdvisorBrief, request_id: str, actor_id: str, actor_role: str, model_version: str
) -> None:
    db.execute(
        "INSERT INTO advisor_briefs VALUES (?, ?, ?, ?, ?)",
        (
            brief.brief_id,
            brief.prediction_id,
            brief.status,
            brief.version,
            json.dumps(brief.to_dict(), ensure_ascii=False),
        ),
    )
    audit(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="brief.created",
        entity_type="advisor_brief",
        entity_id=brief.brief_id,
        request_id=request_id,
        new_status=brief.status,
        model_version=model_version,
        prompt_version=brief.prompt_version,
    )
