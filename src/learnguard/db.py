"""SQLite/PostgreSQL store compatibility layer; writes and audit share a transaction."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .contracts import AdvisorBrief, RiskPrediction

POSTGRES_PREFIXES = ("postgres://", "postgresql://", "postgresql+psycopg://")
EXPECTED_POSTGRES_REVISION = "0004_hot_path_indexes"


class _HybridRow:
    """Small compatibility wrapper for SQLite and SQLAlchemy row access."""

    def __init__(self, row):
        # psycopg decodes JSONB as Python containers while SQLite returns JSON
        # text. Keep the repository's existing JSON decoding contract stable.
        self._mapping = {
            key: json.dumps(value) if isinstance(value, (dict, list)) else value
            for key, value in row._mapping.items()
        }
        self._values = tuple(self._mapping.values())

    def __getitem__(self, key):
        return self._values[key] if isinstance(key, int) else self._mapping[key]

    def __iter__(self):
        return iter(self._mapping)

    def __len__(self):
        return len(self._mapping)

    def keys(self):
        return self._mapping.keys()


class _PostgresResult:
    def __init__(self, result):
        self._result = result
        self.rowcount = result.rowcount

    def fetchone(self):
        row = self._result.fetchone()
        return _HybridRow(row) if row is not None else None

    def fetchall(self):
        return [_HybridRow(row) for row in self._result.fetchall()]


class _PostgresConnection:
    def __init__(self, connection):
        self._connection = connection

    @staticmethod
    def _sql_and_params(sql, params):
        # Translate SQLite qmark binds while preserving quoted strings,
        # identifiers, and SQL comments.
        pieces = []
        index = 0
        i = 0
        quote = None
        while i < len(sql):
            char = sql[i]
            if quote:
                pieces.append(char)
                if char == quote:
                    if i + 1 < len(sql) and sql[i + 1] == quote:
                        pieces.append(sql[i + 1])
                        i += 1
                    else:
                        quote = None
                elif char == "\\" and quote == "'" and i + 1 < len(sql):
                    pieces.append(sql[i + 1])
                    i += 1
            elif char in ("'", '"', "`"):
                quote = char
                pieces.append(char)
            elif sql.startswith("--", i):
                end = sql.find("\n", i)
                if end < 0:
                    pieces.append(sql[i:])
                    break
                pieces.append(sql[i : end + 1])
                i = end
            elif sql.startswith("/*", i):
                end = sql.find("*/", i + 2)
                end = len(sql) - 2 if end < 0 else end
                pieces.append(sql[i : end + 2])
                i = end + 1
            elif char == "?":
                pieces.append(f":p{index}")
                index += 1
            else:
                pieces.append(char)
            i += 1
        sql = "".join(pieces)
        bind_values = {f"p{i}": value for i, value in enumerate(params or ())}
        ignore_conflicts = bool(
            re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", sql, flags=re.IGNORECASE)
        )
        sql = re.sub(r"INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", sql, flags=re.IGNORECASE)
        if ignore_conflicts and "ON CONFLICT" not in sql.upper():
            sql = sql.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
        json_paths = {
            "$.student_key.id_student": "student_key,id_student",
            "$.predicted_label": "predicted_label",
            "$.risk_score": "risk_score",
        }
        for path, pg_path in json_paths.items():
            sql = sql.replace(
                f"json_extract(payload_json, '{path}')",
                f"payload_json::jsonb #>> '{{{pg_path}}}'",
            )
            sql = sql.replace(
                f"json_extract(r.payload_json, '{path}')",
                f"r.payload_json::jsonb #>> '{{{pg_path}}}'",
            )
        sql = re.sub(
            r"r\.payload_json::jsonb #>> '(\{risk_score\})'",
            r"(r.payload_json::jsonb #>> '\1')::double precision",
            sql,
        )
        sql = re.sub(
            r"(?<!r\.)payload_json::jsonb #>> '(\{risk_score\})'",
            r"(payload_json::jsonb #>> '\1')::double precision",
            sql,
        )
        sql = re.sub(
            r"r\.payload_json::jsonb #>> '(\{predicted_label\})'",
            r"(r.payload_json::jsonb #>> '\1')::integer",
            sql,
        )
        sql = re.sub(
            r"(?<!r\.)payload_json::jsonb #>> '(\{predicted_label\})'",
            r"(payload_json::jsonb #>> '\1')::integer",
            sql,
        )
        return sql, bind_values

    def execute(self, sql, params=()):
        from sqlalchemy import text
        from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

        converted, values = self._sql_and_params(sql, params)
        try:
            return _PostgresResult(self._connection.execute(text(converted), values))
        except IntegrityError as exc:
            raise sqlite3.IntegrityError(str(exc.orig)) from exc
        except OperationalError as exc:
            raise sqlite3.OperationalError(str(exc.orig)) from exc
        except SQLAlchemyError as exc:
            raise sqlite3.DatabaseError(str(exc.orig or exc)) from exc


def _postgres_url(value: str) -> bool:
    return value.startswith(POSTGRES_PREFIXES)


SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS model_versions (
  model_version TEXT PRIMARY KEY, manifest_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feature_snapshots (
  snapshot_id TEXT PRIMARY KEY, student_key_json TEXT NOT NULL, cutoff_day INTEGER NOT NULL,
  schema_version TEXT NOT NULL, features_json TEXT NOT NULL, dataset_version TEXT
);
CREATE TABLE IF NOT EXISTS prediction_runs (
  run_id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL, model_version TEXT NOT NULL,
  created_at TEXT NOT NULL, record_count INTEGER NOT NULL, dataset_sha256 TEXT,
  dataset_version TEXT, source_dataset_sha256 TEXT, feature_schema_version TEXT,
  cutoff_day INTEGER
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
  model_version TEXT, prompt_version TEXT, request_id TEXT NOT NULL,
  guidelines_version TEXT
);
CREATE TABLE IF NOT EXISTS assistant_threads (
  thread_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, actor_role TEXT NOT NULL DEFAULT 'advisor',
  student_id TEXT, module_code TEXT, presentation_code TEXT, title TEXT NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'ACTIVE'
);
CREATE TABLE IF NOT EXISTS assistant_messages (
  message_id TEXT PRIMARY KEY, thread_id TEXT NOT NULL, sender_role TEXT NOT NULL,
  content TEXT NOT NULL, citations_json TEXT, generation_method TEXT,
  provider_model TEXT, latency_ms INTEGER, validation_status TEXT, created_at TEXT NOT NULL,
  FOREIGN KEY(thread_id) REFERENCES assistant_threads(thread_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS assistant_feedback (
  feedback_id TEXT PRIMARY KEY, message_id TEXT NOT NULL, actor_id TEXT NOT NULL,
  rating TEXT NOT NULL, category TEXT, comment TEXT, created_at TEXT NOT NULL,
  FOREIGN KEY(message_id) REFERENCES assistant_messages(message_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_assistant_msg_thread ON assistant_messages(thread_id, created_at);
CREATE INDEX IF NOT EXISTS idx_assistant_thr_actor ON assistant_threads(actor_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_risk_factors_prediction ON risk_factors(prediction_id);
CREATE INDEX IF NOT EXISTS idx_case_decisions_prediction
  ON case_decisions(prediction_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_interventions_decision ON interventions(decision_id);
CREATE INDEX IF NOT EXISTS idx_follow_ups_intervention ON follow_ups(intervention_id);
CREATE INDEX IF NOT EXISTS idx_audit_events_timestamp
  ON audit_events(timestamp DESC, event_id DESC);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_events
BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_events
BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
CREATE TABLE IF NOT EXISTS schema_migrations (
  version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS oidc_users (
  subject TEXT PRIMARY KEY, active INTEGER NOT NULL DEFAULT 1,
  updated_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(path: str | Path):
    path = str(path)
    if _postgres_url(path):
        from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

        url = path.replace("postgres://", "postgresql+psycopg://", 1).replace(
            "postgresql://", "postgresql+psycopg://", 1
        )
        engine = _engine(url)
        try:
            with engine.begin() as connection:
                yield _PostgresConnection(connection)
        except IntegrityError as exc:
            raise sqlite3.IntegrityError(str(exc.orig)) from exc
        except OperationalError as exc:
            raise sqlite3.OperationalError(str(exc.orig)) from exc
        except SQLAlchemyError as exc:
            raise sqlite3.DatabaseError(str(exc.orig or exc)) from exc
        return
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


_ENGINES = {}


def _engine(url):
    from sqlalchemy import create_engine

    if url not in _ENGINES:
        _ENGINES[url] = create_engine(url, pool_pre_ping=True, future=True)
    return _ENGINES[url]


def init_db(path: str | Path) -> None:
    if _postgres_url(str(path)):
        from sqlalchemy import inspect

        engine = _engine(
            str(path)
            .replace("postgres://", "postgresql+psycopg://", 1)
            .replace("postgresql://", "postgresql+psycopg://", 1)
        )
        tables = set(inspect(engine).get_table_names())
        if "alembic_version" not in tables or "risk_predictions" not in tables:
            raise RuntimeError("PostgreSQL schema is not migrated; run `learnguard migrate` first")
        from sqlalchemy import text

        with engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none()
        if revision != EXPECTED_POSTGRES_REVISION:
            raise RuntimeError(
                "PostgreSQL migration revision is not supported; "
                "run `learnguard migrate` before starting the API"
            )
        return
    with connect(path) as db:
        db.executescript(SCHEMA)
        db.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (1, utc_now()),
        )
        columns = {row[1] for row in db.execute("PRAGMA table_info(prediction_runs)")}
        if "dataset_sha256" not in columns:
            db.execute("ALTER TABLE prediction_runs ADD COLUMN dataset_sha256 TEXT")
        db.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (2, utc_now()),
        )
        audit_columns = {row[1] for row in db.execute("PRAGMA table_info(audit_events)")}
        if "guidelines_version" not in audit_columns:
            db.execute("ALTER TABLE audit_events ADD COLUMN guidelines_version TEXT")
        db.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (3, utc_now()),
        )
        db.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (4, utc_now()),
        )
        for column, column_type in (
            ("dataset_version", "TEXT"),
            ("source_dataset_sha256", "TEXT"),
            ("feature_schema_version", "TEXT"),
            ("cutoff_day", "INTEGER"),
        ):
            if column not in columns:
                db.execute(f"ALTER TABLE prediction_runs ADD COLUMN {column} {column_type}")
        snapshot_columns = {row[1] for row in db.execute("PRAGMA table_info(feature_snapshots)")}
        if "dataset_version" not in snapshot_columns:
            db.execute("ALTER TABLE feature_snapshots ADD COLUMN dataset_version TEXT")
        db.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (5, utc_now()),
        )


def oidc_subject_is_active(db, subject: str) -> bool:
    row = db.execute("SELECT active FROM oidc_users WHERE subject=?", (subject,)).fetchone()
    return bool(row and row[0])


def oidc_subject_status(db, subject: str) -> bool | None:
    row = db.execute("SELECT active FROM oidc_users WHERE subject=?", (subject,)).fetchone()
    return bool(row[0]) if row else None


def set_oidc_subject_active(db, subject: str, active: bool) -> None:
    db.execute(
        "INSERT INTO oidc_users(subject, active, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(subject) DO UPDATE SET active=excluded.active, updated_at=excluded.updated_at",
        (subject, bool(active), utc_now()),
    )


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
    guidelines_version: str | None = None,
) -> None:
    db.execute(
        """INSERT INTO audit_events (
          event_id, timestamp, actor_id, actor_role, action, entity_type, entity_id,
          previous_status, new_status, model_version, prompt_version, request_id,
          guidelines_version
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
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
            guidelines_version,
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
    started_at: str | None = None,
) -> bool:
    dataset_sha256 = manifest.get("inference_dataset_sha256", manifest.get("dataset_sha256"))
    source_dataset_sha256 = manifest.get("source_dataset_sha256") or manifest.get(
        "source_fingerprint"
    )
    dataset_version = manifest.get("source_dataset_version")
    feature_schema_version = manifest.get("feature_schema_version")
    cutoff_day = manifest.get("cutoff_day")
    existing_run = db.execute(
        "SELECT model_version, dataset_sha256, dataset_version, source_dataset_sha256 "
        "FROM prediction_runs WHERE idempotency_key=?",
        (idempotency_key,),
    ).fetchone()
    if existing_run:
        existing_sha = existing_run["dataset_sha256"]
        if existing_run["model_version"] != manifest["model_version"]:
            raise ValueError("idempotency key was already used with a different model")
        if dataset_sha256 and existing_sha and existing_sha != dataset_sha256:
            raise ValueError("idempotency key was already used with a different dataset")
        if dataset_version and existing_run["dataset_version"] not in (None, dataset_version):
            raise ValueError("idempotency key was already used with a different dataset version")
        if source_dataset_sha256 and existing_run["source_dataset_sha256"] not in (
            None,
            source_dataset_sha256,
        ):
            raise ValueError("idempotency key was already used with different source dataset files")
        if dataset_sha256 and not existing_sha:
            default_key = f"{manifest['model_version']}:{dataset_sha256}"
            if idempotency_key != default_key:
                raise ValueError(
                    "existing run has no dataset checksum; choose a new idempotency key"
                )
        return False
    if dataset_sha256 and feature_schema_version:
        # Same model, snapshot CSV and feature schema: a different idempotency
        # key must not import the same predictions a second time.
        duplicate = db.execute(
            "SELECT run_id FROM prediction_runs WHERE model_version=? "
            "AND dataset_sha256=? AND feature_schema_version=? AND record_count > 0 "
            "ORDER BY created_at DESC, run_id DESC LIMIT 1",
            (manifest["model_version"], dataset_sha256, feature_schema_version),
        ).fetchone()
        if duplicate:
            return False
    model_metadata = {
        key: value
        for key, value in manifest.items()
        if key
        not in {
            "dataset_sha256",
            "inference_dataset_sha256",
            "dataset_sha256_semantics",
            "data_manifest_sha256",
            "source_fingerprint",
            "source_dataset_sha256",
            "source_dataset_version",
            "source_imported_at",
            "source_storage",
            "source_content_verified",
            "raw_source_files",
            "source_manifest_verified",
            "run_started_at",
        }
    }
    db.execute(
        "INSERT OR IGNORE INTO model_versions VALUES (?, ?)",
        (manifest["model_version"], json.dumps(model_metadata)),
    )
    db.execute(
        "INSERT INTO prediction_runs "
        "(run_id, idempotency_key, model_version, created_at, record_count, dataset_sha256, "
        "dataset_version, source_dataset_sha256, feature_schema_version, cutoff_day) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            run_id,
            idempotency_key,
            manifest["model_version"],
            started_at or utc_now(),
            len(predictions),
            dataset_sha256,
            dataset_version,
            source_dataset_sha256,
            feature_schema_version,
            cutoff_day,
        ),
    )
    for prediction in predictions:
        data = prediction.to_dict()
        cohort_id = (
            f"{prediction.student_key.code_module}|{prediction.student_key.code_presentation}"
        )
        db.execute(
            "INSERT OR IGNORE INTO feature_snapshots"
            "(snapshot_id, student_key_json, cutoff_day, schema_version, features_json, "
            "dataset_version) VALUES (?, ?, ?, ?, ?, ?)",
            (
                prediction.feature_snapshot_id,
                json.dumps(data["student_key"]),
                prediction.cutoff_day,
                manifest["feature_schema_version"],
                json.dumps(
                    (snapshots or {}).get(prediction.feature_snapshot_id, {}), allow_nan=False
                ),
                dataset_version,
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
                json.dumps(data, allow_nan=False),
                bool(prediction.is_demo),
            ),
        )
        for factor in prediction.risk_factors:
            db.execute(
                "INSERT INTO risk_factors VALUES (?, ?, ?)",
                (
                    factor.evidence_id,
                    prediction.prediction_id,
                    json.dumps(factor.__dict__, allow_nan=False),
                ),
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


def _active_notebook_run(db) -> str | None:
    row = db.execute(
        "SELECT run_id FROM prediction_runs WHERE model_version LIKE 'notebook-%' "
        "ORDER BY created_at DESC, run_id DESC LIMIT 1"
    ).fetchone()
    return row[0] if row else None


def list_predictions(db, cohort_id: str) -> list[dict]:
    active_run = _active_notebook_run(db)
    rows = db.execute(
        "SELECT payload_json FROM risk_predictions WHERE cohort_id=?"
        + (" AND run_id=?" if active_run else ""),
        (cohort_id, active_run) if active_run else (cohort_id,),
    ).fetchall()
    return sorted(
        (json.loads(row[0]) for row in rows),
        key=lambda item: item["risk_score"] if item["risk_score"] is not None else -1,
        reverse=True,
    )


def list_cohorts(db) -> list[dict]:
    active_run = _active_notebook_run(db)
    rows = db.execute(
        """SELECT cohort_id, COUNT(*) AS total_count,
                  SUM(CASE WHEN status='READY' THEN 1 ELSE 0 END) AS ready_count,
                  SUM(CASE WHEN json_extract(payload_json, '$.predicted_label')=1
                           THEN 1 ELSE 0 END) AS high_risk_count,
                  (SUM(CASE WHEN is_demo THEN 1 ELSE 0 END) > 0) AS is_demo,
                  MAX(model_version) AS model_version
           FROM risk_predictions"""
        + (" WHERE run_id=?" if active_run else "")
        + " GROUP BY cohort_id ORDER BY cohort_id",
        (active_run,) if active_run else (),
    ).fetchall()
    return [
        {
            "cohort_id": row["cohort_id"],
            "code_module": row["cohort_id"].split("|", 1)[0],
            "code_presentation": row["cohort_id"].split("|", 1)[-1],
            "total_count": row["total_count"],
            "ready_count": row["ready_count"],
            "high_risk_count": row["high_risk_count"],
            "is_demo": bool(row["is_demo"]),
            "model_version": row["model_version"],
        }
        for row in rows
    ]


def list_predictions_summary(
    db,
    *,
    cohort_id: str,
    page: int = 1,
    page_size: int = 20,
    risk_only: bool = False,
    search: str | None = None,
    status: str | None = None,
    sort_by: str = "risk_score",
    sort_dir: str = "desc",
) -> dict:
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page must be >= 1 and page_size must be 1..100")
    if status and status not in {"READY", "INSUFFICIENT_DATA", "PREDICTION_FAILED"}:
        raise ValueError("invalid prediction status")

    valid_sorts = {
        "risk_score": "json_extract(r.payload_json, '$.risk_score')",
        "id_student": "json_extract(r.payload_json, '$.student_key.id_student')",
    }
    if sort_by not in valid_sorts:
        raise ValueError("invalid sort_by; allowed: risk_score, id_student")
    norm_dir = sort_dir.lower()
    if norm_dir not in {"asc", "desc"}:
        raise ValueError("invalid sort_dir; allowed: asc, desc")
    direction = "ASC" if norm_dir == "asc" else "DESC"
    order_clause = f"{valid_sorts[sort_by]} {direction}, r.prediction_id ASC"

    where = ["r.cohort_id=?"]
    params: list = [cohort_id]
    active_run = _active_notebook_run(db)
    if active_run:
        where.append("r.run_id=?")
        params.append(active_run)
    if risk_only:
        where.append("json_extract(r.payload_json, '$.predicted_label')=1")
    if search:
        where.append("json_extract(r.payload_json, '$.student_key.id_student') LIKE ?")
        params.append(f"%{search.strip()}%")
    if status:
        where.append("r.status=?")
        params.append(status)
    predicate = " AND ".join(where)

    total = db.execute(
        f"SELECT COUNT(*) FROM risk_predictions r WHERE {predicate}", params
    ).fetchone()[0]
    rows = db.execute(
        f"""SELECT r.prediction_id, r.payload_json,
                   b.status AS brief_status,
                   (SELECT c.disposition FROM case_decisions c
                    WHERE c.prediction_id=r.prediction_id
                    ORDER BY c.created_at DESC, c.decision_id DESC LIMIT 1) AS latest_case_disposition
            FROM risk_predictions r
            LEFT JOIN advisor_briefs b ON b.prediction_id=r.prediction_id
            WHERE {predicate}
            ORDER BY {order_clause} LIMIT ? OFFSET ?""",
        [*params, page_size, (page - 1) * page_size],
    ).fetchall()
    items = []
    for row in rows:
        prediction = json.loads(row["payload_json"])
        items.append(
            {
                key: prediction[key]
                for key in (
                    "prediction_id",
                    "student_key",
                    "risk_score",
                    "threshold",
                    "predicted_label",
                    "status",
                    "model_version",
                    "is_demo",
                    "cutoff_day",
                )
            }
            | {
                "has_brief": row["brief_status"] is not None,
                "brief_status": row["brief_status"],
                "latest_case_disposition": row["latest_case_disposition"],
            }
        )

    stats_row = db.execute(
        """SELECT COUNT(*) AS total,
                  SUM(CASE WHEN status='READY' THEN 1 ELSE 0 END) AS ready_count,
                  SUM(CASE WHEN json_extract(payload_json, '$.predicted_label')=1
                           THEN 1 ELSE 0 END) AS high_risk_count,
                  SUM(CASE WHEN status='INSUFFICIENT_DATA' THEN 1 ELSE 0 END) AS insufficient_data_count,
                  SUM(CASE WHEN status='PREDICTION_FAILED' THEN 1 ELSE 0 END) AS failed_count,
                  (SUM(CASE WHEN is_demo THEN 1 ELSE 0 END) > 0) AS is_demo
           FROM risk_predictions WHERE cohort_id=?"""
        + (" AND run_id=?" if active_run else ""),
        (cohort_id, active_run) if active_run else (cohort_id,),
    ).fetchone()
    stats = {
        key: int(stats_row[key] or 0)
        for key in (
            "total",
            "ready_count",
            "high_risk_count",
            "insufficient_data_count",
            "failed_count",
        )
    }
    stats["is_demo"] = bool(stats_row["is_demo"])
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "stats": stats,
    }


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
        "WHERE brief_id=? ORDER BY created_at DESC, review_id DESC LIMIT 1",
        (brief["brief_id"],),
    ).fetchone()
    revision = db.execute(
        "SELECT edited_text FROM advisor_reviews WHERE brief_id=? AND edited_text IS NOT NULL "
        "ORDER BY created_at DESC, review_id DESC LIMIT 1",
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
        guidelines_version=brief.guidelines_version,
    )


@contextmanager
def _as_connection(db: sqlite3.Connection | str | Path):
    if isinstance(db, (str, Path)):
        with connect(db) as conn:
            yield conn
    else:
        yield db


def create_assistant_thread(
    db: sqlite3.Connection | str | Path,
    thread_id: str | None = None,
    actor_id: str | None = None,
    actor_role: str = "advisor",
    student_id: str | None = None,
    module_code: str | None = None,
    presentation_code: str | None = None,
    title: str = "",
    *,
    status: str = "ACTIVE",
    created_at: str | None = None,
) -> dict:
    tid = thread_id or f"th-{uuid4().hex[:12]}"
    now = created_at or utc_now()
    t_title = title or (f"Hỗ trợ SV {student_id}" if student_id else "Cuộc trò chuyện mới")
    act_id = actor_id or "anonymous"
    with _as_connection(db) as conn:
        conn.execute(
            """INSERT INTO assistant_threads VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                tid,
                act_id,
                actor_role,
                student_id,
                module_code,
                presentation_code,
                t_title,
                now,
                now,
                status,
            ),
        )
    return {
        "thread_id": tid,
        "actor_id": act_id,
        "actor_role": actor_role,
        "student_id": student_id,
        "module_code": module_code,
        "presentation_code": presentation_code,
        "title": t_title,
        "created_at": now,
        "updated_at": now,
        "status": status,
    }


def list_assistant_threads(
    db: sqlite3.Connection | str | Path,
    actor_id: str | None = None,
) -> list[dict]:
    with _as_connection(db) as conn:
        if actor_id is not None:
            rows = conn.execute(
                """SELECT t.*, COUNT(m.message_id) AS message_count
                   FROM assistant_threads t
                   LEFT JOIN assistant_messages m ON m.thread_id = t.thread_id
                   WHERE t.actor_id = ?
                   GROUP BY t.thread_id
                   ORDER BY t.updated_at DESC""",
                (actor_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT t.*, COUNT(m.message_id) AS message_count
                   FROM assistant_threads t
                   LEFT JOIN assistant_messages m ON m.thread_id = t.thread_id
                   GROUP BY t.thread_id
                   ORDER BY t.updated_at DESC"""
            ).fetchall()
        return [dict(row) for row in rows]


def get_assistant_thread(
    db: sqlite3.Connection | str | Path,
    thread_id: str,
) -> dict | None:
    with _as_connection(db) as conn:
        row = conn.execute(
            """SELECT t.*, COUNT(m.message_id) AS message_count
               FROM assistant_threads t
               LEFT JOIN assistant_messages m ON m.thread_id = t.thread_id
               WHERE t.thread_id = ?
               GROUP BY t.thread_id""",
            (thread_id,),
        ).fetchone()
        return dict(row) if row and row["thread_id"] is not None else None


def insert_assistant_message(
    db: sqlite3.Connection | str | Path,
    message_id: str | None = None,
    thread_id: str = "",
    sender_role: str = "user",
    content: str = "",
    citations: list | str | None = None,
    generation_method: str | None = None,
    provider_model: str | None = None,
    latency_ms: int | None = None,
    validation_status: str | None = None,
    created_at: str | None = None,
) -> dict:
    mid = message_id or f"msg-{uuid4().hex[:12]}"
    now = created_at or utc_now()
    if isinstance(citations, (list, dict)):
        citations_json = json.dumps(citations, ensure_ascii=False)
        citations_list = citations if isinstance(citations, list) else [citations]
    elif isinstance(citations, str):
        citations_json = citations
        try:
            parsed = json.loads(citations)
            citations_list = parsed if isinstance(parsed, list) else [parsed]
        except (json.JSONDecodeError, TypeError, ValueError):
            citations_list = [citations]
    else:
        citations_json = json.dumps([])
        citations_list = []

    with _as_connection(db) as conn:
        conn.execute(
            """INSERT INTO assistant_messages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                mid,
                thread_id,
                sender_role,
                content,
                citations_json,
                generation_method,
                provider_model,
                latency_ms,
                validation_status,
                now,
            ),
        )
        conn.execute(
            """UPDATE assistant_threads SET updated_at = ? WHERE thread_id = ?""",
            (now, thread_id),
        )
    return {
        "message_id": mid,
        "thread_id": thread_id,
        "sender_role": sender_role,
        "content": content,
        "citations": citations_list,
        "citations_json": citations_json,
        "generation_method": generation_method,
        "provider_model": provider_model,
        "latency_ms": latency_ms,
        "validation_status": validation_status,
        "created_at": now,
    }


def list_assistant_messages(
    db: sqlite3.Connection | str | Path,
    thread_id: str,
) -> list[dict]:
    with _as_connection(db) as conn:
        rows = conn.execute(
            """SELECT * FROM assistant_messages WHERE thread_id = ? ORDER BY created_at ASC""",
            (thread_id,),
        ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            try:
                item["citations"] = (
                    json.loads(item["citations_json"]) if item.get("citations_json") else []
                )
            except (json.JSONDecodeError, TypeError, ValueError):
                item["citations"] = []
            items.append(item)
        return items


def insert_assistant_feedback(
    db: sqlite3.Connection | str | Path,
    feedback_id: str | None = None,
    message_id: str = "",
    actor_id: str = "",
    rating: str = "THUMBS_UP",
    category: str | None = None,
    comment: str | None = None,
    created_at: str | None = None,
) -> dict:
    fid = feedback_id or f"fb-{uuid4().hex[:12]}"
    now = created_at or utc_now()
    with _as_connection(db) as conn:
        conn.execute(
            """INSERT INTO assistant_feedback VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                fid,
                message_id,
                actor_id,
                rating,
                category,
                comment,
                now,
            ),
        )
    return {
        "feedback_id": fid,
        "message_id": message_id,
        "actor_id": actor_id,
        "rating": rating,
        "category": category,
        "comment": comment,
        "created_at": now,
    }
