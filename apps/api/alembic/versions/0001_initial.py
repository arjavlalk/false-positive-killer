"""Initial database schema for triage runs, findings, and human decisions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "triage_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("sarif_filename", sa.String(length=256), nullable=False),
        sa.Column("workspace_label", sa.String(length=256), nullable=False),
        sa.Column("tool_name", sa.String(length=128), nullable=False),
        sa.Column("tool_version", sa.String(length=128), nullable=False),
        sa.Column("sarif_sha256", sa.String(length=64), nullable=False),
        sa.Column("reproducibility_json", sa.Text(), nullable=False),
        sa.Column("total_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confirmed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("likely_fp_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("needs_review_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("not_repro_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("human_approved_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("human_overridden_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_triage_runs_sarif_sha256", "triage_runs", ["sarif_sha256"])

    op.create_table(
        "findings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("triage_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("finding_key", sa.String(length=128), nullable=False),
        sa.Column("tool", sa.String(length=128), nullable=False),
        sa.Column("rule_id", sa.String(length=256), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("uri", sa.String(length=1024), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("automated_status", sa.String(length=64), nullable=False),
        sa.Column("verifier_id", sa.String(length=128), nullable=False),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("finding_json", sa.Text(), nullable=False),
        sa.Column("context_json", sa.Text(), nullable=False),
        sa.Column("outcome_json", sa.Text(), nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("safety_disclaimer", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_findings_run_id", "findings", ["run_id"])
    op.create_index("ix_findings_finding_key", "findings", ["finding_key"])
    op.create_index("ix_findings_tool", "findings", ["tool"])
    op.create_index("ix_findings_rule_id", "findings", ["rule_id"])
    op.create_index("ix_findings_severity", "findings", ["severity"])
    op.create_index("ix_findings_automated_status", "findings", ["automated_status"])

    op.create_table(
        "human_decisions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "finding_pk",
            sa.String(length=64),
            sa.ForeignKey("findings.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("decided_status", sa.String(length=64), nullable=True),
        sa.Column("reviewer", sa.String(length=120), nullable=True),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_human_decisions_state", "human_decisions", ["state"])


def downgrade() -> None:
    op.drop_table("human_decisions")
    op.drop_table("findings")
    op.drop_table("triage_runs")
