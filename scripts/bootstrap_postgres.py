"""Provision runtime grants as DBA, migrate as owner, then grant runtime access."""

from __future__ import annotations

import os

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql


def _to_psycopg_url(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def main():
    migration_url = _to_psycopg_url(os.environ["LEARNGUARD_MIGRATION_DATABASE_URL"])
    configured_admin_url = os.environ.get("LEARNGUARD_DB_ADMIN_URL")
    if os.environ.get("LEARNGUARD_ENV") == "production" and not configured_admin_url:
        raise RuntimeError("Production requires a separate LEARNGUARD_DB_ADMIN_URL")
    admin_url = _to_psycopg_url(
        configured_admin_url or os.environ["LEARNGUARD_MIGRATION_DATABASE_URL"]
    )
    runtime_password = os.environ["LEARNGUARD_RUNTIME_DB_PASSWORD"]
    with psycopg.connect(admin_url, autocommit=True) as conn:
        admin_user = conn.execute("SELECT current_user").fetchone()[0]
        database_name = conn.execute("SELECT current_database()").fetchone()[0]
        exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", ("learnguard_runtime",)
        ).fetchone()
        if exists:
            conn.execute(
                sql.SQL(
                    "ALTER ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier("learnguard_runtime"), sql.Literal(runtime_password))
            )
        else:
            conn.execute(
                sql.SQL(
                    "CREATE ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier("learnguard_runtime"), sql.Literal(runtime_password))
            )
        migrator_exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", ("learnguard_migrator",)
        ).fetchone()
        if not migrator_exists:
            raise RuntimeError("Provision the learnguard_migrator role before running migrations")
        conn.execute(
            sql.SQL("GRANT CONNECT, CREATE ON DATABASE {} TO learnguard_migrator").format(
                sql.Identifier(database_name)
            )
        )
        conn.execute("GRANT USAGE, CREATE ON SCHEMA public TO learnguard_migrator")
        conn.execute("CREATE SCHEMA IF NOT EXISTS oulad AUTHORIZATION learnguard_migrator")
        conn.execute("ALTER SCHEMA oulad OWNER TO learnguard_migrator")
        conn.execute("ALTER ROLE learnguard_runtime SET search_path = public, oulad")
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        conn.execute("REVOKE CREATE ON SCHEMA public, oulad FROM learnguard_runtime")
        memberships = conn.execute(
            """SELECT parent.rolname
               FROM pg_auth_members membership
               JOIN pg_roles parent ON parent.oid=membership.roleid
               JOIN pg_roles member ON member.oid=membership.member
               WHERE member.rolname='learnguard_runtime'"""
        ).fetchall()
        for (granted_role,) in memberships:
            conn.execute(
                sql.SQL("REVOKE {} FROM learnguard_runtime").format(sql.Identifier(granted_role))
            )

    with psycopg.connect(migration_url) as conn:
        migration_user = conn.execute("SELECT current_user").fetchone()[0]
        migration_database = conn.execute("SELECT current_database()").fetchone()[0]
        if migration_user != "learnguard_migrator" or migration_database != database_name:
            raise RuntimeError(
                "LEARNGUARD_MIGRATION_DATABASE_URL must connect as learnguard_migrator "
                "to the database provisioned by the admin URL"
            )
        if os.environ.get("LEARNGUARD_ENV") == "production" and migration_user == admin_user:
            raise RuntimeError("Production DBA and migration credentials must be separate")
    if admin_user != migration_user:
        with psycopg.connect(admin_url) as conn:
            migrator_flags = conn.execute(
                "SELECT rolsuper FROM pg_roles WHERE rolname='learnguard_migrator'"
            ).fetchone()
        if not migrator_flags or migrator_flags[0]:
            raise RuntimeError("The migration role must not be a PostgreSQL superuser")

    command.upgrade(Config("alembic.ini"), "head")

    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO learnguard_runtime").format(
                sql.Identifier(database_name)
            )
        )
        conn.execute("GRANT USAGE ON SCHEMA public, oulad TO learnguard_runtime")
        conn.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO learnguard_runtime"
        )
        conn.execute("REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM learnguard_runtime")
        conn.execute("REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM learnguard_runtime")
        conn.execute("GRANT SELECT ON alembic_version TO learnguard_runtime")
        conn.execute("REVOKE UPDATE, DELETE ON oulad.imports FROM learnguard_runtime")
        conn.execute("REVOKE UPDATE, DELETE ON oulad.source_rows FROM learnguard_runtime")
        conn.execute("GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA oulad TO learnguard_runtime")
        conn.execute("GRANT UPDATE ON oulad.imports TO learnguard_runtime")
        conn.execute(
            "ALTER DEFAULT PRIVILEGES FOR ROLE learnguard_migrator IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO learnguard_runtime"
        )
        conn.execute(
            "ALTER DEFAULT PRIVILEGES FOR ROLE learnguard_migrator IN SCHEMA oulad GRANT SELECT, INSERT ON TABLES TO learnguard_runtime"
        )
        checks = conn.execute(
            """SELECT
                 has_database_privilege('learnguard_runtime', current_database(), 'CREATE'),
                 has_schema_privilege('learnguard_runtime', 'public', 'CREATE'),
                 has_schema_privilege('learnguard_runtime', 'oulad', 'CREATE'),
                 has_table_privilege('learnguard_runtime', 'audit_events', 'UPDATE'),
                 has_table_privilege('learnguard_runtime', 'audit_events', 'DELETE'),
                 has_table_privilege('learnguard_runtime', 'audit_events', 'TRUNCATE'),
                 runtime.rolsuper OR runtime.rolcreatedb OR runtime.rolcreaterole OR runtime.rolbypassrls,
                 EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member=runtime.oid),
                 EXISTS (SELECT 1 FROM pg_database d WHERE d.datname=current_database() AND d.datdba=runtime.oid),
                 EXISTS (SELECT 1 FROM pg_namespace n WHERE n.nspname IN ('public','oulad') AND n.nspowner=runtime.oid),
                 EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                         WHERE n.nspname IN ('public','oulad') AND c.relowner=runtime.oid)
               FROM pg_roles runtime WHERE runtime.rolname='learnguard_runtime'"""
        ).fetchone()
        if not checks or any(checks):
            raise RuntimeError(
                "Runtime role still has schema, audit, ownership, or elevated privileges"
            )
    print("PostgreSQL schema ready; migrations ran as owner and runtime has no DDL grants")


if __name__ == "__main__":
    main()
