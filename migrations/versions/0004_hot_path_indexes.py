"""Add the three hot-path indexes PostgreSQL still lacked.

Evidence lookups by prediction, interventions by decision and the newest-first
audit listing had no usable index. Case decisions and follow-ups already carry
composite indexes from 0001, so they are not repeated here; the SQLite schema in
``db.py`` does add them because SQLite never had those indexes.

Revision ID: 0004_hot_path_indexes
Revises: 0003_audit_immutability
"""

from alembic import op

revision = "0004_hot_path_indexes"
down_revision = "0003_audit_immutability"
branch_labels = None
depends_on = None


INDEXES = [
    ("idx_risk_factors_prediction", "risk_factors", "prediction_id"),
    ("idx_interventions_decision", "interventions", "decision_id"),
    ("idx_audit_events_timestamp", "audit_events", "timestamp DESC, event_id DESC"),
]


def upgrade():
    for name, table, columns in INDEXES:
        op.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({columns})")


def downgrade():
    for name, _table, _columns in INDEXES:
        op.execute(f"DROP INDEX IF EXISTS {name}")
