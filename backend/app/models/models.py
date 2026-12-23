from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    default_branch: Mapped[str] = mapped_column(String(120), default="main")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    external_id: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(300))
    component: Mapped[str] = mapped_column(String(160), index=True)
    file_path: Mapped[str] = mapped_column(String(500))
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    active: Mapped[int] = mapped_column(Integer, default=1)


class TestMapping(Base):
    __tablename__ = "test_mappings"
    __table_args__ = (UniqueConstraint("repo_name", "source_path", "test_external_id", name="uq_mapping"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    repo_name: Mapped[str] = mapped_column(String(200), index=True)
    source_path: Mapped[str] = mapped_column(String(500), index=True)
    component: Mapped[str] = mapped_column(String(160), index=True)
    test_external_id: Mapped[str] = mapped_column(String(200), index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)


class QualityRun(Base):
    __tablename__ = "quality_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_type: Mapped[str] = mapped_column(String(80), index=True)
    repository: Mapped[str] = mapped_column(String(200), index=True)
    commit_sha: Mapped[str] = mapped_column(String(160), default="working-tree")
    environment: Mapped[str] = mapped_column(String(80), default="qa")
    status: Mapped[str] = mapped_column(String(40), default="QUEUED", index=True)
    selected_tests: Mapped[list[str]] = mapped_column(JSON, default=list)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FailureRecord(Base):
    __tablename__ = "failure_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("quality_runs.id"), index=True)
    test_id: Mapped[str] = mapped_column(String(200), index=True)
    message: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(100), default="UNKNOWN", index=True)
    root_cause: Mapped[str] = mapped_column(String(300), default="Undetermined")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    owner: Mapped[str] = mapped_column(String(160), default="Unassigned")
    analysis_source: Mapped[str] = mapped_column(String(40), default="heuristic")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class DataReservation(Base):
    __tablename__ = "data_reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(80), index=True)
    resource_key: Mapped[str] = mapped_column(String(200), index=True)
    environment: Mapped[str] = mapped_column(String(80), default="qa")
    status: Mapped[str] = mapped_column(String(40), default="RESERVED", index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class EnvironmentCheck(Base):
    __tablename__ = "environment_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    environment: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[str] = mapped_column(String(40), index=True)
    results: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class Audit(Base):
    __tablename__ = "quality_audit"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(200))
    target: Mapped[str] = mapped_column(String(200))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class Quarantine(Base):
    __tablename__ = "quality_quarantine"
    case: Mapped[str] = mapped_column(String(80), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
