"""SQLAlchemy models and session factory for the LearnGuard system database.

Stores audit logs (FR-09), system configuration (including the risk threshold),
and review-queue status used by the orchestrator.
"""

from __future__ import annotations

import enum
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import JSON, DateTime, Enum, Float, Integer, String, Text, create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from config.settings import Settings, get_settings


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for LearnGuard ORM models."""


class HITLAction(str, enum.Enum):
    """Advisor review actions recorded in audit logs (FR-07 / FR-09)."""

    APPROVE = "Approve"
    EDIT = "Edit"
    REJECT = "Reject"


class QueueItemStatus(str, enum.Enum):
    """Lifecycle of a student case on the advisor review queue."""

    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"


class AuditLog(Base):
    """Immutable advisor decision record written one-way by the audit engine."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    action: Mapped[HITLAction] = mapped_column(Enum(HITLAction), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    student_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class SystemConfiguration(Base):
    """Key/value runtime knobs (thresholds, feature flags) persisted in System DB."""

    __tablename__ = "system_configuration"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class QueueStatus(Base):
    """Orchestrator queue row for a student inference case (no PII names/emails)."""

    __tablename__ = "queue_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[QueueItemStatus] = mapped_column(
        Enum(QueueItemStatus), nullable=False, default=QueueItemStatus.PENDING, index=True
    )
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    advisor_brief: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    shap_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def _ensure_sqlite_parent(database_url: str, sqlite_path: Path | None) -> None:
    if sqlite_path is None:
        return
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)


def get_engine(settings: Settings | None = None) -> Engine:
    """Create (or reuse) the SQLAlchemy engine for the configured database URL."""
    global _engine
    cfg = settings or get_settings()
    if _engine is not None and str(_engine.url) == cfg.database_url:
        return _engine

    connect_args: dict[str, Any] = {}
    if cfg.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        _ensure_sqlite_parent(cfg.database_url, cfg.sqlite_database_path())

    _engine = create_engine(cfg.database_url, future=True, connect_args=connect_args)
    return _engine


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Return a sessionmaker bound to the current engine."""
    global _SessionLocal
    engine = get_engine(settings)
    if _SessionLocal is None or _SessionLocal.kw.get("bind") is not engine:
        _SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Yield a short-lived session (FastAPI-style dependency)."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(settings: Settings | None = None) -> None:
    """Create tables and seed default configuration keys if they are missing."""
    cfg = settings or get_settings()
    engine = get_engine(cfg)
    Base.metadata.create_all(bind=engine)
    session_factory = get_session_factory(cfg)
    with session_factory() as session:
        _seed_default_config(session, cfg)
        session.commit()


def _seed_default_config(session: Session, cfg: Settings) -> None:
    defaults: list[tuple[str, str, str]] = [
        (
            "risk_threshold",
            str(cfg.risk_threshold),
            "Minimum P(Risk) to flag a student for advisor review (FR-03).",
        ),
        (
            "vle_date_cutoff",
            str(cfg.vle_date_cutoff),
            "Inclusive maximum VLE relative date allowed at inference (FR-01/FR-02).",
        ),
        ("model_version", cfg.model_version, "Active LightGBM artifact version label."),
        ("prompt_version", cfg.prompt_version, "Active advisor-brief prompt version label."),
    ]
    existing_keys = set(session.scalars(select(SystemConfiguration.key)).all())
    for key, value, description in defaults:
        if key in existing_keys:
            continue
        session.add(SystemConfiguration(key=key, value=value, description=description))


def get_config_value(session: Session, key: str, default: str | None = None) -> str | None:
    """Fetch a persisted configuration value by key."""
    row = session.scalar(select(SystemConfiguration).where(SystemConfiguration.key == key))
    if row is None:
        return default
    return row.value


def reset_engine() -> None:
    """Dispose the cached engine (used by tests)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
