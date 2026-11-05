"""Record OULAD dataset versions and prediction provenance.

Revision ID: 0002_dataset_traceability
Revises: 0001_postgresql_pilot
"""

from alembic import op

revision = "0002_dataset_traceability"
down_revision = "0001_postgresql_pilot"
branch_labels = None
depends_on = None


DDL = [
    "ALTER TABLE oulad.imports ADD COLUMN dataset_version TEXT",
    "ALTER TABLE oulad.imports ADD COLUMN row_count BIGINT",
    "ALTER TABLE oulad.imports ADD COLUMN content_sha256 TEXT",
    (
        "UPDATE oulad.imports SET dataset_version = 'oulad-' || left(dataset_sha256, 16) "
        "WHERE dataset_version IS NULL"
    ),
    (
        "UPDATE oulad.imports i SET row_count = ("
        "SELECT COUNT(*) FROM oulad.source_rows r WHERE r.dataset_sha256 = i.dataset_sha256"
        ") WHERE i.row_count IS NULL"
    ),
    "CREATE INDEX idx_oulad_import_version ON oulad.imports(dataset_version)",
    "ALTER TABLE prediction_runs ADD COLUMN dataset_version TEXT",
    "ALTER TABLE prediction_runs ADD COLUMN source_dataset_sha256 TEXT",
    "ALTER TABLE prediction_runs ADD COLUMN feature_schema_version TEXT",
    "ALTER TABLE prediction_runs ADD COLUMN cutoff_day INTEGER",
    "CREATE INDEX idx_runs_model_dataset ON prediction_runs(model_version, dataset_sha256)",
    "ALTER TABLE feature_snapshots ADD COLUMN dataset_version TEXT",
    "CREATE INDEX idx_snapshots_dataset ON feature_snapshots(dataset_version)",
]


def upgrade():
    for statement in DDL:
        op.execute(statement)


def downgrade():
    op.execute("DROP INDEX IF EXISTS idx_snapshots_dataset")
    op.execute("ALTER TABLE feature_snapshots DROP COLUMN IF EXISTS dataset_version")
    op.execute("DROP INDEX IF EXISTS idx_runs_model_dataset")
    op.execute("ALTER TABLE prediction_runs DROP COLUMN IF EXISTS cutoff_day")
    op.execute("ALTER TABLE prediction_runs DROP COLUMN IF EXISTS feature_schema_version")
    op.execute("ALTER TABLE prediction_runs DROP COLUMN IF EXISTS source_dataset_sha256")
    op.execute("ALTER TABLE prediction_runs DROP COLUMN IF EXISTS dataset_version")
    op.execute("DROP INDEX IF EXISTS idx_oulad_import_version")
    op.execute("ALTER TABLE oulad.imports DROP COLUMN IF EXISTS content_sha256")
    op.execute("ALTER TABLE oulad.imports DROP COLUMN IF EXISTS row_count")
    op.execute("ALTER TABLE oulad.imports DROP COLUMN IF EXISTS dataset_version")
