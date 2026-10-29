"""Central workflow hub: inference → SHAP → advisor brief → HITL queue (FR-03–FR-09)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping
from uuid import uuid4

import pandas as pd

from config.settings import Settings, get_settings
from src.core.audit_logger import AuditLoggingEngine
from sqlalchemy import select

from src.core.database import (
    HITLAction,
    QueueItemStatus,
    QueueStatus,
    get_config_value,
    get_session_factory,
    init_db,
)
from src.llm.api_client import LLMAPIClient, LLMAPIError
from src.llm.fallback import FallbackHandler
from src.llm.schemas import AdvisorBrief
from src.ml.explainability import SHAPExplainerEngine
from src.ml.model_loader import ModelLoader
from src.ml.preprocessor import FeaturePreprocessor

ACTION_TO_STATUS = {
    HITLAction.APPROVE: QueueItemStatus.APPROVED,
    HITLAction.EDIT: QueueItemStatus.EDITED,
    HITLAction.REJECT: QueueItemStatus.REJECTED,
}


@dataclass
class StudentCase:
    """In-memory queue item rendered by the dashboard (no PII names/emails)."""

    student_id: str
    risk_score: float
    top_shap_features: dict[str, Any]
    advisor_brief: dict[str, Any]
    status: str = QueueItemStatus.PENDING.value
    signals: dict[str, Any] = field(default_factory=dict)


class OrchestratorService:
    """Coordinates ML inference, LLM/fallback briefs, queue persistence, and HITL."""

    def __init__(
        self,
        settings: Settings | None = None,
        model_loader: ModelLoader | None = None,
        preprocessor: FeaturePreprocessor | None = None,
        explainer: SHAPExplainerEngine | None = None,
        llm_client: LLMAPIClient | None = None,
        fallback: FallbackHandler | None = None,
        audit_logger: AuditLoggingEngine | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        init_db(self.settings)
        self.session_id = uuid4().hex
        self.preprocessor = preprocessor or FeaturePreprocessor(self.settings)
        self.model_loader = model_loader or ModelLoader(self.settings)
        self.explainer = explainer or SHAPExplainerEngine(self.model_loader)
        self.llm_client = llm_client or LLMAPIClient(self.settings)
        self.fallback = fallback or FallbackHandler()
        self.audit_logger = audit_logger or AuditLoggingEngine(self.settings)
        self.queue: list[StudentCase] = []

    def risk_threshold(self) -> float:
        """Read the live threshold from System DB, falling back to settings."""
        session_factory = get_session_factory(self.settings)
        with session_factory() as session:
            raw = get_config_value(session, "risk_threshold", str(self.settings.risk_threshold))
        try:
            return float(raw) if raw is not None else self.settings.risk_threshold
        except ValueError:
            return self.settings.risk_threshold

    def run_inference(self, frame: pd.DataFrame) -> list[StudentCase]:
        """ML dataflow: features → preprocessor → model → SHAP → briefs → queue."""
        student_ids = self.preprocessor.extract_student_ids(frame)
        features = self.preprocessor.transform(frame)
        risk_scores = self.model_loader.predict_risk(features)
        shap_payloads = self.explainer.explain(features, risk_scores, student_ids)

        threshold = self.risk_threshold()
        cases: list[StudentCase] = []
        for index, payload in enumerate(shap_payloads):
            if payload["risk_score"] < threshold:
                continue
            signals = self._row_signals(frame.iloc[index])
            brief = self.build_advisor_brief(payload, signals, threshold)
            case = StudentCase(
                student_id=payload["student_id"],
                risk_score=payload["risk_score"],
                top_shap_features=payload["top_shap_features"],
                advisor_brief=brief.model_dump(),
                signals=signals,
            )
            cases.append(case)
            self._persist_queue_row(case)

        cases.sort(key=lambda item: item.risk_score, reverse=True)
        self.queue = cases
        return cases

    def build_advisor_brief(
        self,
        shap_payload: Mapping[str, Any],
        student_signals: Mapping[str, Any] | None = None,
        risk_threshold: float | None = None,
    ) -> AdvisorBrief:
        """LLM path with automatic rule-based fallback (FR-08)."""
        threshold = self.risk_threshold() if risk_threshold is None else risk_threshold
        try:
            return self.llm_client.generate_brief(
                shap_payload, student_signals=student_signals, risk_threshold=threshold
            )
        except LLMAPIError as exc:
            return self.fallback.brief_from_error(
                {
                    "student_id": shap_payload.get("student_id"),
                    "risk_score": shap_payload.get("risk_score"),
                    "risk_threshold": threshold,
                    "top_shap_features": shap_payload.get("top_shap_features"),
                    "student_signals": student_signals or {},
                },
                error=exc,
            )

    def apply_hitl_action(
        self,
        student_id: str,
        action: HITLAction | str,
        user_id: str,
        reason: str | None = None,
        edited_brief: Mapping[str, Any] | None = None,
    ) -> StudentCase | None:
        """Update queue state (Kết quả sau duyệt) and dispatch an audit record."""
        hitl_action = action if isinstance(action, HITLAction) else HITLAction(action)
        case = self.pop_queue(student_id)
        if case is None:
            return None

        case.status = ACTION_TO_STATUS[hitl_action].value
        if hitl_action is HITLAction.EDIT and edited_brief:
            merged = dict(case.advisor_brief)
            merged.update(dict(edited_brief))
            merged["source"] = merged.get("source", "llm")
            case.advisor_brief = merged

        self._update_queue_row(case)
        self.audit_logger.log_action(
            user_id=user_id,
            action=hitl_action,
            student_id=student_id,
            reason=reason,
            decision_payload={
                "student_id": student_id,
                "status": case.status,
                "risk_score": case.risk_score,
                "top_shap_features": case.top_shap_features,
                "advisor_brief": case.advisor_brief,
                "session_id": self.session_id,
            },
        )
        return case

    def pop_queue(self, student_id: str) -> StudentCase | None:
        """Remove a case from the in-memory pending queue after a HITL action."""
        remaining: list[StudentCase] = []
        matched: StudentCase | None = None
        for case in self.queue:
            if matched is None and case.student_id == student_id:
                matched = case
                continue
            remaining.append(case)
        self.queue = remaining
        return matched

    def current_case(self) -> StudentCase | None:
        return self.queue[0] if self.queue else None

    def _persist_queue_row(self, case: StudentCase) -> None:
        session_factory = get_session_factory(self.settings)
        with session_factory() as session:
            session.add(
                QueueStatus(
                    student_id=case.student_id,
                    status=QueueItemStatus.PENDING,
                    risk_score=case.risk_score,
                    session_id=self.session_id,
                    advisor_brief=case.advisor_brief,
                    shap_payload={
                        "student_id": case.student_id,
                        "risk_score": case.risk_score,
                        "top_shap_features": case.top_shap_features,
                    },
                )
            )
            session.commit()

    def _update_queue_row(self, case: StudentCase) -> None:
        session_factory = get_session_factory(self.settings)
        with session_factory() as session:
            row = session.scalar(
                select(QueueStatus)
                .where(
                    QueueStatus.student_id == case.student_id,
                    QueueStatus.session_id == self.session_id,
                )
                .order_by(QueueStatus.id.desc())
            )
            if row is None:
                return
            row.status = QueueItemStatus(case.status)
            row.advisor_brief = case.advisor_brief
            session.commit()

    @staticmethod
    def _row_signals(row: pd.Series) -> dict[str, Any]:
        blocked = {
            "name",
            "full_name",
            "student_name",
            "first_name",
            "last_name",
            "email",
            "email_address",
        }
        signals: dict[str, Any] = {}
        for key, value in row.to_dict().items():
            if key.lower() in blocked:
                continue
            if key in {"student_id", "id_student"}:
                continue
            if pd.isna(value):
                continue
            if hasattr(value, "item"):
                value = value.item()
            signals[str(key)] = value
        return signals
