"""Asynchronous one-way audit writer for HITL advisor actions (FR-09)."""

from __future__ import annotations

import atexit
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Mapping

from config.settings import Settings, get_settings
from src.core.database import AuditLog, HITLAction, get_session_factory


class AuditLoggingEngine:
    """Normalize HITL actions and persist them without blocking the UI thread."""

    def __init__(self, settings: Settings | None = None, max_workers: int = 1) -> None:
        self.settings = settings or get_settings()
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="audit-log")
        self._closed = False
        atexit.register(self.shutdown)

    def log_action(
        self,
        user_id: str,
        action: HITLAction | str,
        decision_payload: Mapping[str, Any],
        student_id: str | None = None,
        reason: str | None = None,
        model_version: str | None = None,
        prompt_version: str | None = None,
    ) -> Future[int]:
        """Dispatch an audit insert asynchronously; returns a Future of the new row id."""
        record = {
            "user_id": user_id,
            "action": action if isinstance(action, HITLAction) else HITLAction(action),
            "decision_payload": dict(decision_payload),
            "student_id": student_id,
            "reason": reason,
            "model_version": model_version or self.settings.model_version,
            "prompt_version": prompt_version or self.settings.prompt_version,
        }
        return self._executor.submit(self._write_record, record)

    def log_action_sync(self, **kwargs: Any) -> int:
        """Blocking variant used by tests."""
        return self.log_action(**kwargs).result()

    def _write_record(self, record: dict[str, Any]) -> int:
        session_factory = get_session_factory(self.settings)
        with session_factory() as session:
            row = AuditLog(
                user_id=record["user_id"],
                action=record["action"],
                model_version=record["model_version"],
                prompt_version=record["prompt_version"],
                student_id=record["student_id"],
                reason=record["reason"],
                decision_payload=record["decision_payload"],
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return int(row.id)

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._executor.shutdown(wait=True)
