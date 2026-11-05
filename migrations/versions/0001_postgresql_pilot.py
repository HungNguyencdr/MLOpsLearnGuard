"""Create PostgreSQL system and OULAD schemas.

Revision ID: 0001_postgresql_pilot
Revises:
"""
from alembic import op

revision = "0001_postgresql_pilot"
down_revision = None
branch_labels = None
depends_on = None


DDL = [
    "CREATE SCHEMA IF NOT EXISTS oulad",
    "CREATE TABLE model_versions (model_version TEXT PRIMARY KEY, manifest_json TEXT NOT NULL)",
    "CREATE TABLE feature_snapshots (snapshot_id TEXT PRIMARY KEY, student_key_json TEXT NOT NULL, cutoff_day INTEGER NOT NULL, schema_version TEXT NOT NULL, features_json TEXT NOT NULL)",
    "CREATE TABLE prediction_runs (run_id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL, model_version TEXT NOT NULL REFERENCES model_versions(model_version), created_at TEXT NOT NULL, record_count INTEGER NOT NULL, dataset_sha256 TEXT)",
    "CREATE TABLE risk_predictions (prediction_id TEXT PRIMARY KEY, run_id TEXT REFERENCES prediction_runs(run_id), cohort_id TEXT NOT NULL, snapshot_id TEXT NOT NULL REFERENCES feature_snapshots(snapshot_id), model_version TEXT NOT NULL REFERENCES model_versions(model_version), status TEXT NOT NULL, payload_json TEXT NOT NULL, is_demo BOOLEAN NOT NULL DEFAULT FALSE)",
    "CREATE INDEX idx_predictions_cohort ON risk_predictions(cohort_id)",
    "CREATE INDEX idx_predictions_run_cohort ON risk_predictions(run_id, cohort_id)",
    "CREATE TABLE risk_factors (evidence_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL REFERENCES risk_predictions(prediction_id), payload_json TEXT NOT NULL)",
    "CREATE TABLE advisor_briefs (brief_id TEXT PRIMARY KEY, prediction_id TEXT UNIQUE NOT NULL REFERENCES risk_predictions(prediction_id), status TEXT NOT NULL, version INTEGER NOT NULL, payload_json TEXT NOT NULL)",
    "CREATE TABLE advisor_reviews (review_id TEXT PRIMARY KEY, brief_id TEXT NOT NULL REFERENCES advisor_briefs(brief_id), base_version INTEGER NOT NULL, decision TEXT NOT NULL, actor_id TEXT NOT NULL, reason TEXT NOT NULL, edited_text TEXT, created_at TEXT NOT NULL)",
    "CREATE INDEX idx_reviews_brief_created ON advisor_reviews(brief_id, created_at DESC, review_id DESC)",
    "CREATE TABLE case_decisions (decision_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL REFERENCES risk_predictions(prediction_id), disposition TEXT NOT NULL, actor_id TEXT NOT NULL, reason TEXT NOT NULL, action_owner TEXT, follow_up_day TEXT, created_at TEXT NOT NULL)",
    "CREATE INDEX idx_decisions_prediction_created ON case_decisions(prediction_id, created_at DESC, decision_id DESC)",
    "CREATE TABLE interventions (intervention_id TEXT PRIMARY KEY, decision_id TEXT NOT NULL REFERENCES case_decisions(decision_id), action TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL, created_at TEXT NOT NULL)",
    "CREATE TABLE follow_ups (follow_up_id TEXT PRIMARY KEY, intervention_id TEXT NOT NULL REFERENCES interventions(intervention_id), note TEXT NOT NULL, created_at TEXT NOT NULL)",
    "CREATE TABLE audit_events (event_id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, actor_id TEXT NOT NULL, actor_role TEXT NOT NULL, action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, previous_status TEXT, new_status TEXT, model_version TEXT, prompt_version TEXT, request_id TEXT NOT NULL, guidelines_version TEXT)",
    "CREATE INDEX idx_audit_entity_timestamp ON audit_events(entity_type, entity_id, timestamp)",
    "CREATE TABLE assistant_threads (thread_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, actor_role TEXT NOT NULL DEFAULT 'advisor', student_id TEXT, module_code TEXT, presentation_code TEXT, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'ACTIVE')",
    "CREATE INDEX idx_assistant_thr_actor ON assistant_threads(actor_id, updated_at DESC)",
    "CREATE TABLE assistant_messages (message_id TEXT PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES assistant_threads(thread_id) ON DELETE CASCADE, sender_role TEXT NOT NULL, content TEXT NOT NULL, citations_json TEXT, generation_method TEXT, provider_model TEXT, latency_ms INTEGER, validation_status TEXT, created_at TEXT NOT NULL)",
    "CREATE INDEX idx_assistant_msg_thread ON assistant_messages(thread_id, created_at)",
    "CREATE TABLE assistant_feedback (feedback_id TEXT PRIMARY KEY, message_id TEXT NOT NULL REFERENCES assistant_messages(message_id) ON DELETE CASCADE, actor_id TEXT NOT NULL, rating TEXT NOT NULL, category TEXT, comment TEXT, created_at TEXT NOT NULL)",
    "CREATE TABLE oidc_users (subject TEXT PRIMARY KEY, active BOOLEAN NOT NULL DEFAULT TRUE, updated_at TEXT NOT NULL)",
    # Retained for lossless SQLite migration metadata; Alembic owns schema versioning.
    "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)",
    "CREATE TABLE oulad.imports (dataset_sha256 TEXT PRIMARY KEY, imported_at TIMESTAMPTZ NOT NULL DEFAULT now(), manifest JSONB NOT NULL)",
    "CREATE TABLE oulad.source_rows (dataset_sha256 TEXT NOT NULL REFERENCES oulad.imports(dataset_sha256) ON DELETE CASCADE, source_table TEXT NOT NULL, row_number INTEGER NOT NULL, payload JSONB NOT NULL, PRIMARY KEY(dataset_sha256, source_table, row_number))",
    "CREATE INDEX idx_oulad_source_lookup ON oulad.source_rows(source_table, dataset_sha256)",
    "CREATE INDEX idx_prediction_status_cohort ON risk_predictions(cohort_id, status, prediction_id)",
    "CREATE INDEX idx_briefs_prediction_status ON advisor_briefs(prediction_id, status)",
    "CREATE INDEX idx_followups_intervention_created ON follow_ups(intervention_id, created_at DESC, follow_up_id DESC)",
    "CREATE FUNCTION prevent_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'audit is append only'; END; $$",
    "CREATE TRIGGER audit_no_update BEFORE UPDATE OR DELETE ON audit_events FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation()",
]


def upgrade():
    for statement in DDL:
        op.execute(statement)


def downgrade():
    op.execute("DROP SCHEMA IF EXISTS oulad CASCADE")
    op.execute("DROP TABLE IF EXISTS assistant_feedback, assistant_messages, assistant_threads, oidc_users, schema_migrations, audit_events, follow_ups, interventions, case_decisions, advisor_reviews, advisor_briefs, risk_factors, risk_predictions, prediction_runs, feature_snapshots, model_versions CASCADE")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_mutation()")
