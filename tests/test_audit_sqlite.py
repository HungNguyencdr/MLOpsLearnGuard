"""BE-05: SQLite ``audit_events`` is append-only and keeps every required field.

PostgreSQL immutability (UPDATE/DELETE/TRUNCATE, runtime role bypass, migration
re-run) is covered by ``tests/test_audit_postgres.py``; this module proves the same
guarantees on the SQLite path used by local development and the test client.
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure worktree's src is used even if an editable install exists in site-packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from learnguard.db import audit, connect, init_db

REQUIRED_FIELDS = (
    "actor_id",
    "actor_role",
    "action",
    "entity_type",
    "entity_id",
    "request_id",
    "timestamp",
)


class SqliteAuditImmutabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = Path(self.temp.name) / "audit.db"
        init_db(self.db_path)
        # Schema, triggers and indexes must be safe to apply twice.
        init_db(self.db_path)
        self.event_id = self._append()

    def _append(self, action: str = "audit.sqlite_probe") -> str:
        with connect(self.db_path) as db:
            audit(
                db,
                actor_id="advisor-audit",
                actor_role="advisor",
                action=action,
                entity_type="risk_prediction",
                entity_id="pred-audit-1",
                request_id="req-audit-1",
            )
            row = db.execute(
                "SELECT event_id FROM audit_events ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
        return row["event_id"]

    def _count(self, action: str | None = None) -> int:
        with connect(self.db_path) as db:
            if action is None:
                return db.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]
            return db.execute(
                "SELECT COUNT(*) FROM audit_events WHERE action=?", (action,)
            ).fetchone()[0]

    def test_update_is_rejected(self):
        with self.assertRaises(sqlite3.DatabaseError) as ctx, connect(self.db_path) as db:
            db.execute("UPDATE audit_events SET action='hacked' WHERE event_id=?", (self.event_id,))

        self.assertIn("append only", str(ctx.exception))
        self.assertEqual(self._count(), 1)

    def test_delete_is_rejected(self):
        with self.assertRaises(sqlite3.DatabaseError) as ctx, connect(self.db_path) as db:
            db.execute("DELETE FROM audit_events WHERE event_id=?", (self.event_id,))

        self.assertIn("append only", str(ctx.exception))
        self.assertEqual(self._count(), 1)

    def test_event_keeps_every_required_field(self):
        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT actor_id, actor_role, action, entity_type, entity_id, request_id, timestamp "
                "FROM audit_events WHERE event_id=?",
                (self.event_id,),
            ).fetchone()

        for key in REQUIRED_FIELDS:
            self.assertTrue(row[key], f"audit event missing {key}")
        self.assertEqual(row["action"], "audit.sqlite_probe")
        self.assertEqual(row["actor_id"], "advisor-audit")
        self.assertEqual(row["actor_role"], "advisor")
        self.assertEqual(row["entity_id"], "pred-audit-1")
        self.assertEqual(row["request_id"], "req-audit-1")

    def test_failed_transaction_leaves_no_partial_event(self):
        with self.assertRaises(RuntimeError), connect(self.db_path) as db:
            audit(
                db,
                actor_id="advisor-audit",
                actor_role="advisor",
                action="audit.rollback_probe",
                entity_type="risk_prediction",
                entity_id="pred-audit-2",
                request_id="req-audit-2",
            )
            raise RuntimeError("simulated failure after the audit write")

        self.assertEqual(self._count("audit.rollback_probe"), 0)
        self.assertEqual(self._count(), 1)


if __name__ == "__main__":
    unittest.main()
