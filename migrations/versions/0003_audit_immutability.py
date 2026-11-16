"""Make audit_events append-only for every role, including TRUNCATE.

Revision ID: 0003_audit_immutability
Revises: 0002_dataset_traceability
"""

from alembic import op

revision = "0003_audit_immutability"
down_revision = "0002_dataset_traceability"
branch_labels = None
depends_on = None


DDL = [
    """
    CREATE OR REPLACE FUNCTION prevent_audit_mutation() RETURNS trigger
    LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'audit is append only';
    END;
    $$
    """,
    # Row triggers cover the ordinary paths: UPDATE and DELETE.
    "DROP TRIGGER IF EXISTS audit_no_update ON audit_events",
    "CREATE TRIGGER audit_no_update BEFORE UPDATE OR DELETE ON audit_events "
    "FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation()",
    # Row triggers never fire for TRUNCATE, so it needs a statement trigger.
    "DROP TRIGGER IF EXISTS audit_no_truncate ON audit_events",
    "CREATE TRIGGER audit_no_truncate BEFORE TRUNCATE ON audit_events "
    "FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_mutation()",
    "REVOKE TRUNCATE ON audit_events FROM PUBLIC",
    # The runtime role may append and read audit rows, and nothing else. The role
    # only exists in composed/bootstrapped databases, so guard on its presence.
    """
    DO $$
    BEGIN
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'learnguard_runtime') THEN
            EXECUTE 'REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM learnguard_runtime';
            EXECUTE 'GRANT SELECT, INSERT ON audit_events TO learnguard_runtime';
        END IF;
    END;
    $$
    """,
]


def upgrade():
    for statement in DDL:
        op.execute(statement)


def downgrade():
    # Restore the 0001 surface: row-level protection only, no TRUNCATE guard.
    op.execute("DROP TRIGGER IF EXISTS audit_no_truncate ON audit_events")
