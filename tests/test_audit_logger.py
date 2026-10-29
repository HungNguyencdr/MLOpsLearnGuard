"""Tests for the asynchronous audit logging engine (FR-09)."""

from __future__ import annotations

from sqlalchemy import select

from src.core.audit_logger import AuditLoggingEngine
from src.core.database import AuditLog, HITLAction, get_session_factory


def test_audit_logger_persists_required_fields(tmp_settings) -> None:
    engine = AuditLoggingEngine(settings=tmp_settings, max_workers=1)
    try:
        row_id = engine.log_action_sync(
            user_id="advisor-001",
            action="Approve",
            student_id="1002",
            reason="Contacted student; brief accurate.",
            decision_payload={
                "student_id": "1002",
                "risk_score": 0.77,
                "advisor_brief": {"summary": "High risk", "risk_factors": ["avg_score"], "action_plan": ["Call"]},
            },
        )
    finally:
        engine.shutdown()

    assert row_id >= 1
    session_factory = get_session_factory(tmp_settings)
    with session_factory() as session:
        row = session.scalar(select(AuditLog).where(AuditLog.id == row_id))
        assert row is not None
        assert row.user_id == "advisor-001"
        assert row.action is HITLAction.APPROVE
        assert row.model_version == tmp_settings.model_version
        assert row.prompt_version == tmp_settings.prompt_version
        assert row.student_id == "1002"
        assert row.decision_payload["risk_score"] == 0.77
        assert row.timestamp is not None
