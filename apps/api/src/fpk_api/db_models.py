"""SQLAlchemy ORM models for triage runs, findings, and human decisions."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base for FPK persistence."""


class TriageRunORM(Base):
    """Persisted SARIF triage execution."""

    __tablename__ = "triage_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sarif_filename: Mapped[str] = mapped_column(String(256), nullable=False)
    workspace_label: Mapped[str] = mapped_column(String(256), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    tool_version: Mapped[str] = mapped_column(String(128), nullable=False, default="unknown")
    sarif_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reproducibility_json: Mapped[str] = mapped_column(Text, nullable=False)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confirmed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    likely_fp_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    needs_review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    not_repro_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    human_approved_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    human_overridden_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)

    findings: Mapped[list[FindingORM]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="FindingORM.id",
    )


class FindingORM(Base):
    """Persisted normalized finding + deterministic verification outcome."""

    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("triage_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    finding_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    tool: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)
    automated_status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    verifier_id: Mapped[str] = mapped_column(String(128), nullable=False)
    confidence: Mapped[str] = mapped_column(String(32), nullable=False)
    finding_json: Mapped[str] = mapped_column(Text, nullable=False)
    context_json: Mapped[str] = mapped_column(Text, nullable=False)
    outcome_json: Mapped[str] = mapped_column(Text, nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    safety_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)

    run: Mapped[TriageRunORM] = relationship(back_populates="findings")
    decision: Mapped[HumanDecisionORM | None] = relationship(
        back_populates="finding",
        uselist=False,
        cascade="all, delete-orphan",
    )


class HumanDecisionORM(Base):
    """Persisted human-in-the-loop review decision."""

    __tablename__ = "human_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    finding_pk: Mapped[str] = mapped_column(
        String(64), ForeignKey("findings.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    decided_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now
    )

    finding: Mapped[FindingORM] = relationship(back_populates="decision")
