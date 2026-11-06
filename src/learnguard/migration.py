"""One-time, repeatable SQLite to PostgreSQL pilot migration utilities."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

TABLE_ORDER = (
    "model_versions",
    "feature_snapshots",
    "prediction_runs",
    "risk_predictions",
    "risk_factors",
    "advisor_briefs",
    "advisor_reviews",
    "case_decisions",
    "interventions",
    "follow_ups",
    "audit_events",
    "assistant_threads",
    "assistant_messages",
    "assistant_feedback",
    "oidc_users",
    "schema_migrations",
)


def migrate_sqlite_to_postgres(sqlite_path: str | Path, database_url: str) -> dict:
    """Copy current System DB rows without changing identifiers or historical actors."""
    source = sqlite3.connect(f"file:{Path(sqlite_path).resolve()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1).replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    engine = create_engine(database_url, pool_pre_ping=True)
    counts: dict[str, int] = {}
    checksums: dict[str, str] = {}
    try:
        target_tables = set(inspect(engine).get_table_names())
        with engine.begin() as target:
            if "schema_migrations" in target_tables:
                target.execute(text("DELETE FROM schema_migrations"))
            for table in TABLE_ORDER:
                if table not in target_tables:
                    continue
                info = source.execute(f'PRAGMA table_info("{table}")').fetchall()
                columns = [row[1] for row in info]
                if not columns:
                    counts[table] = 0
                    continue
                quoted_columns = ", ".join(f'"{column}"' for column in columns)
                binds = ", ".join(f":v{i}" for i in range(len(columns)))
                insert = text(
                    f'INSERT INTO "{table}" ({quoted_columns}) VALUES ({binds}) ON CONFLICT DO NOTHING'
                )
                primary_key = [
                    row[1]
                    for row in sorted((row for row in info if row[5]), key=lambda row: row[5])
                ]
                order = (
                    ", ".join(f'"{column}"' for column in primary_key)
                    if primary_key
                    else quoted_columns
                )
                source_cursor = source.execute(
                    f'SELECT {quoted_columns} FROM "{table}" ORDER BY {order}'
                )
                source_digest = hashlib.sha256()
                source_count = 0
                while source_batch := source_cursor.fetchmany(1000):
                    records = []
                    for row in source_batch:
                        values = tuple(row)
                        normalized = [
                            bool(value)
                            if (table, column)
                            in {("risk_predictions", "is_demo"), ("oidc_users", "active")}
                            and value is not None
                            else value
                            for column, value in zip(columns, values)
                        ]
                        source_digest.update(
                            json.dumps(
                                normalized, ensure_ascii=False, separators=(",", ":"), default=str
                            ).encode()
                        )
                        source_digest.update(b"\n")
                        records.append({f"v{i}": value for i, value in enumerate(normalized)})
                    target.execute(insert, records)
                    source_count += len(records)
                target_count = target.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar_one()
                if target_count != source_count:
                    raise RuntimeError(f"PostgreSQL row count differs from SQLite for {table}")
                target_cursor = target.execute(
                    text(f'SELECT {quoted_columns} FROM "{table}" ORDER BY {order}')
                )
                target_digest = hashlib.sha256()
                for row in target_cursor:
                    values = [row._mapping[column] for column in columns]
                    normalized = [
                        bool(value)
                        if (table, column)
                        in {("risk_predictions", "is_demo"), ("oidc_users", "active")}
                        and value is not None
                        else value
                        for column, value in zip(columns, values)
                    ]
                    target_digest.update(
                        json.dumps(
                            normalized, ensure_ascii=False, separators=(",", ":"), default=str
                        ).encode()
                    )
                    target_digest.update(b"\n")
                if target_digest.hexdigest() != source_digest.hexdigest():
                    raise RuntimeError(f"PostgreSQL checksum differs from SQLite for {table}")
                counts[table] = source_count
                checksums[table] = source_digest.hexdigest()

            violations = target.execute(
                text("""
                SELECT COUNT(*) FROM risk_predictions r
                LEFT JOIN prediction_runs pr ON pr.run_id = r.run_id
                LEFT JOIN feature_snapshots fs ON fs.snapshot_id = r.snapshot_id
                LEFT JOIN model_versions mv ON mv.model_version = r.model_version
                WHERE (r.run_id IS NOT NULL AND pr.run_id IS NULL)
                   OR fs.snapshot_id IS NULL OR mv.model_version IS NULL
            """)
            ).scalar_one()
            if violations:
                raise RuntimeError("PostgreSQL contains prediction foreign-key violations")
    finally:
        source.close()
        engine.dispose()
    return {"tables": counts, "table_sha256": checksums, "foreign_key_violations": 0}
