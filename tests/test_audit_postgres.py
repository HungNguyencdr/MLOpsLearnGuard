"""BE-05: PostgreSQL audit_events is append-only for owners and for runtime roles.

Run with ``LEARNGUARD_TEST_POSTGRES_URL`` pointing at a disposable database: Alembic is
applied to head and every probe row uses a unique ``event_id`` so runs never collide.
Audit rows are intentionally never removed by tests: deletion is what the migration
forbids. The dedicated role ``learnguard_test_runtime`` is created and dropped per run.
"""

import os
import time
import unittest
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

IN_CI = bool(os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"))


def normalize_url(url: str | None) -> str | None:
    """The project installs psycopg 3, so accept the plain postgresql:// form CI uses."""
    if not url:
        return None
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


URL = normalize_url(os.environ.get("LEARNGUARD_TEST_POSTGRES_URL"))
RUNTIME_ROLE = "learnguard_test_runtime"


def wait_for_postgres(url: str, timeout: int = 60) -> None:
    """Wait for the service container instead of failing on a cold socket."""
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        engine = None
        try:
            engine = create_engine(url, pool_pre_ping=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception as exc:  # noqa: BLE001 - retried until the deadline above
            last_error = exc
            time.sleep(1)
        finally:
            if engine is not None:
                engine.dispose()
    raise RuntimeError(f"PostgreSQL is not reachable at {url}: {last_error}")


INSERT_SQL = text(
    "INSERT INTO audit_events "
    "(event_id, timestamp, actor_id, actor_role, action, entity_type, entity_id, request_id) "
    "VALUES (:event_id, :timestamp, 'auditor-1', 'advisor', :action, 'test', 'entity-1', 'req-1')"
)


def event_id() -> str:
    return f"evt-{uuid4().hex[:16]}"


@unittest.skipUnless(
    URL or IN_CI, "set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests"
)
class AuditImmutabilityTests(unittest.TestCase):
    role_ready = False

    @classmethod
    def setUpClass(cls):
        from alembic import command
        from alembic.config import Config

        if not URL:
            raise RuntimeError(
                "LEARNGUARD_TEST_POSTGRES_URL must be set in CI; PostgreSQL integration "
                "tests may not be skipped there"
            )
        wait_for_postgres(URL)
        # Tests must never inherit the developer's local .env URL (dotenv is loaded on
        # import by learnguard.api), so override instead of setdefault.
        os.environ["LEARNGUARD_MIGRATION_DATABASE_URL"] = URL
        command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "alembic.ini")), "head")
        cls.engine = create_engine(URL, pool_pre_ping=True)
        # The role only exists to exercise "runtime cannot bypass" on real PostgreSQL.
        with suppress(Exception), cls.engine.begin() as conn:
            conn.execute(text(f"DROP OWNED BY {RUNTIME_ROLE}"))
        with suppress(Exception), cls.engine.begin() as conn:
            conn.execute(text(f"DROP ROLE IF EXISTS {RUNTIME_ROLE}"))
        try:
            with cls.engine.begin() as conn:
                conn.execute(text(f"CREATE ROLE {RUNTIME_ROLE} NOLOGIN"))
                conn.execute(text(f"GRANT USAGE ON SCHEMA public TO {RUNTIME_ROLE}"))
                conn.execute(text(f"GRANT SELECT, INSERT ON audit_events TO {RUNTIME_ROLE}"))
            cls.role_ready = True
        except Exception:  # noqa: BLE001 - CI may not allow role creation
            cls.role_ready = False

    @classmethod
    def tearDownClass(cls):
        if cls.role_ready:
            with cls.engine.begin() as conn:
                conn.execute(text(f"REVOKE ALL ON audit_events FROM {RUNTIME_ROLE}"))
                conn.execute(text(f"REVOKE USAGE ON SCHEMA public FROM {RUNTIME_ROLE}"))
            with cls.engine.begin() as conn:
                conn.execute(text(f"DROP ROLE IF EXISTS {RUNTIME_ROLE}"))
        cls.engine.dispose()

    def _insert(self, action: str = "test.event", conn=None) -> str:
        params = {
            "event_id": event_id(),
            "timestamp": "2026-11-11T00:00:00+00:00",
            "action": action,
        }
        if conn is None:
            with self.engine.begin() as own:
                own.execute(INSERT_SQL, params)
        else:
            conn.execute(INSERT_SQL, params)
        return params["event_id"]

    def _count(self, probe: str) -> int:
        with self.engine.connect() as conn:
            return conn.execute(
                text("SELECT COUNT(*) FROM audit_events WHERE event_id=:id"), {"id": probe}
            ).scalar_one()

    def test_valid_insert_is_accepted_and_readable(self):
        probe = self._insert("audit.valid_insert")
        self.assertEqual(self._count(probe), 1)

    def test_update_is_rejected_even_for_the_table_owner(self):
        probe = self._insert("audit.update_probe")
        with self.assertRaises(Exception) as ctx, self.engine.begin() as conn:
            conn.execute(
                text("UPDATE audit_events SET action='hacked' WHERE event_id=:id"),
                {"id": probe},
            )
        self.assertIn("audit is append only", str(ctx.exception))

    def test_delete_is_rejected_even_for_the_table_owner(self):
        probe = self._insert("audit.delete_probe")
        with self.assertRaises(Exception) as ctx, self.engine.begin() as conn:
            conn.execute(text("DELETE FROM audit_events WHERE event_id=:id"), {"id": probe})
        self.assertIn("audit is append only", str(ctx.exception))
        self.assertEqual(self._count(probe), 1)

    def test_truncate_is_rejected(self):
        self._insert("audit.truncate_probe")
        with self.assertRaises(Exception) as ctx, self.engine.begin() as conn:
            conn.execute(text("TRUNCATE audit_events"))
        self.assertIn("audit is append only", str(ctx.exception))

    def test_runtime_role_can_append_but_cannot_bypass_protection(self):
        if not self.role_ready:
            message = "cannot create a dedicated runtime role on this server"
            if IN_CI:
                # CI runs PostgreSQL as a superuser: losing this ability is a real failure.
                self.fail(message)
            self.skipTest(message)

        with self.engine.begin() as conn:
            conn.execute(text(f"SET LOCAL ROLE {RUNTIME_ROLE}"))
            probe = self._insert("audit.runtime_insert", conn=conn)
        self.assertEqual(self._count(probe), 1)

        attempts = [
            ("UPDATE audit_events SET action='hacked' WHERE event_id=:id", {"id": probe}),
            ("DELETE FROM audit_events WHERE event_id=:id", {"id": probe}),
            ("TRUNCATE audit_events", {}),
            ("ALTER TABLE audit_events DISABLE TRIGGER ALL", {}),
        ]
        for statement, params in attempts:
            with self.assertRaises(Exception) as ctx, self.engine.begin() as conn:
                conn.execute(text(f"SET LOCAL ROLE {RUNTIME_ROLE}"))
                conn.execute(text(statement), params)
            message = str(ctx.exception).lower()
            self.assertTrue(
                "permission denied" in message
                or "audit is append only" in message
                or "must be owner" in message,
                f"{statement} was not blocked: {message}",
            )
        self.assertEqual(self._count(probe), 1)

    def test_rolled_back_transaction_leaves_no_partial_row(self):
        probe = event_id()
        with self.assertRaises(RuntimeError), self.engine.begin() as conn:
            conn.execute(
                INSERT_SQL,
                {
                    "event_id": probe,
                    "timestamp": "2026-11-11T00:00:00+00:00",
                    "action": "audit.rollback_probe",
                },
            )
            raise RuntimeError("simulated failure after the audit write")
        self.assertEqual(self._count(probe), 0)

    def test_immutability_migration_is_rerunnable(self):
        from alembic import command
        from alembic.config import Config

        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.downgrade(config, "0002_dataset_traceability")
        command.upgrade(config, "head")

        probe = self._insert("audit.migration_rerun")
        with self.assertRaises(Exception) as ctx, self.engine.begin() as conn:
            conn.execute(
                text("UPDATE audit_events SET action='hacked' WHERE event_id=:id"), {"id": probe}
            )
        self.assertIn("audit is append only", str(ctx.exception))
        with self.assertRaises(Exception) as ctx, self.engine.begin() as conn:
            conn.execute(text("TRUNCATE audit_events"))
        self.assertIn("audit is append only", str(ctx.exception))
        self.assertEqual(self._count(probe), 1)


if __name__ == "__main__":
    unittest.main()
