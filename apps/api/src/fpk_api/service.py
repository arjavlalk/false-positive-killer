"""Persistence and business logic service bridging fpk-core with SQLAlchemy."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from fpk_api.db_models import FindingORM, HumanDecisionORM, TriageRunORM
from fpk_api.schemas import (
    HumanDecisionRequest,
    OverviewStatsResponse,
    PersistedFindingDTO,
    TriageRunDetailDTO,
    TriageRunSummaryDTO,
    VerifierMetadataDTO,
)
from fpk_core import (
    FALSE_POSITIVE_DISCLAIMER,
    BenchmarkReport,
    HumanDecision,
    HumanDecisionState,
    NormalizedFinding,
    ReproducibilityMetadata,
    SourceContext,
    TriageEngine,
    TriageReport,
    TriageResult,
    TriageStatus,
    TriageSummaryCounts,
    VerificationOutcome,
    get_default_verifiers,
    run_benchmark,
)
from fpk_core.security import redact_secrets


def _orm_to_finding_dto(row: FindingORM) -> PersistedFindingDTO:
    finding = NormalizedFinding.model_validate_json(row.finding_json)
    context = SourceContext.model_validate_json(row.context_json)
    outcome = VerificationOutcome.model_validate_json(row.outcome_json)
    dec = row.decision
    if dec is None:
        human_decision = HumanDecision()
    else:
        human_decision = HumanDecision(
            state=HumanDecisionState(dec.state),
            decided_status=TriageStatus(dec.decided_status) if dec.decided_status else None,
            reviewer=dec.reviewer,
            note=dec.note,
            decided_at=dec.decided_at,
        )
    return PersistedFindingDTO(
        id=row.id,
        run_id=row.run_id,
        finding=finding,
        context=context,
        outcome=outcome,
        human_decision=human_decision,
        ai_summary=row.ai_summary,
        safety_disclaimer=row.safety_disclaimer,
        created_at=row.created_at,
    )


def _run_orm_to_summary(run: TriageRunORM) -> TriageRunSummaryDTO:
    pending = max(0, run.total_count - run.human_approved_count - run.human_overridden_count)
    return TriageRunSummaryDTO(
        id=run.id,
        sarif_filename=run.sarif_filename,
        workspace_label=run.workspace_label,
        tool_name=run.tool_name,
        tool_version=run.tool_version,
        sarif_sha256=run.sarif_sha256,
        summary=TriageSummaryCounts(
            total=run.total_count,
            confirmed=run.confirmed_count,
            likely_false_positive=run.likely_fp_count,
            needs_review=run.needs_review_count,
            not_reproducible=run.not_repro_count,
            human_approved=run.human_approved_count,
            human_overridden=run.human_overridden_count,
            human_pending=pending,
        ),
        created_at=run.created_at,
    )


def run_triage_and_persist(
    db: Session,
    sarif_payload: bytes,
    workspace_root: Path,
    workspace_label: str,
    sarif_filename: str,
    command: str,
    max_bytes: int,
) -> TriageRunDetailDTO:
    """Execute deterministic TriageEngine and persist run + findings + pending decisions."""
    engine = TriageEngine()
    report = engine.triage_sarif(
        sarif_payload=sarif_payload,
        workspace_root=workspace_root,
        sarif_filename=sarif_filename,
        command=command,
        workspace_label=workspace_label,
        max_bytes=max_bytes,
    )

    run_id = report.report_id
    run_row = TriageRunORM(
        id=run_id,
        sarif_filename=report.sarif_filename,
        workspace_label=report.workspace_label,
        tool_name=report.reproducibility.tool_name,
        tool_version=report.reproducibility.tool_version,
        sarif_sha256=report.reproducibility.sarif_sha256,
        reproducibility_json=report.reproducibility.model_dump_json(),
        total_count=report.summary.total,
        confirmed_count=report.summary.confirmed,
        likely_fp_count=report.summary.likely_false_positive,
        needs_review_count=report.summary.needs_review,
        not_repro_count=report.summary.not_reproducible,
        human_approved_count=0,
        human_overridden_count=0,
        created_at=report.reproducibility.executed_at,
    )
    db.add(run_row)

    for item in report.results:
        finding_pk = str(uuid.uuid4())
        f_row = FindingORM(
            id=finding_pk,
            run_id=run_id,
            finding_key=item.finding.finding_id,
            tool=item.finding.tool,
            rule_id=item.finding.rule_id,
            severity=item.finding.severity.value,
            uri=item.finding.uri,
            start_line=item.finding.start_line,
            end_line=item.finding.end_line,
            automated_status=item.outcome.status.value,
            verifier_id=item.outcome.verifier_id,
            confidence=item.outcome.confidence,
            finding_json=item.finding.model_dump_json(),
            context_json=item.context.model_dump_json(),
            outcome_json=item.outcome.model_dump_json(),
            ai_summary=item.ai_summary,
            safety_disclaimer=item.safety_disclaimer,
            created_at=report.reproducibility.executed_at,
        )
        d_row = HumanDecisionORM(
            id=str(uuid.uuid4()),
            finding_pk=finding_pk,
            state=HumanDecisionState.PENDING.value,
            decided_status=None,
            reviewer=None,
            note="",
            decided_at=None,
        )
        db.add(f_row)
        db.add(d_row)

    db.commit()
    detail = get_run_detail(db, run_id)
    if detail is None:
        raise RuntimeError("Failed to reload newly created triage run")
    return detail


def list_runs(db: Session, limit: int = 50) -> list[TriageRunSummaryDTO]:
    stmt = select(TriageRunORM).order_by(TriageRunORM.created_at.desc()).limit(limit)
    rows = db.scalars(stmt).all()
    return [_run_orm_to_summary(r) for r in rows]


def get_run_detail(db: Session, run_id: str) -> TriageRunDetailDTO | None:
    stmt = (
        select(TriageRunORM)
        .options(selectinload(TriageRunORM.findings).selectinload(FindingORM.decision))
        .where(TriageRunORM.id == run_id)
    )
    run = db.scalar(stmt)
    if run is None:
        return None
    repro = ReproducibilityMetadata.model_validate_json(run.reproducibility_json)
    summary = _run_orm_to_summary(run).summary
    findings = [_orm_to_finding_dto(f) for f in run.findings]
    return TriageRunDetailDTO(
        id=run.id,
        sarif_filename=run.sarif_filename,
        workspace_label=run.workspace_label,
        reproducibility=repro,
        summary=summary,
        findings=findings,
        false_positive_disclaimer=FALSE_POSITIVE_DISCLAIMER,
        created_at=run.created_at,
    )


def list_findings(
    db: Session,
    run_id: str | None = None,
    status: str | None = None,
    severity: str | None = None,
    tool: str | None = None,
    rule_id: str | None = None,
    human_state: str | None = None,
    q: str | None = None,
    limit: int = 200,
) -> list[PersistedFindingDTO]:
    stmt = (
        select(FindingORM)
        .join(FindingORM.decision, isouter=True)
        .options(selectinload(FindingORM.decision))
        .order_by(FindingORM.created_at.desc(), FindingORM.start_line.asc())
    )
    if run_id:
        stmt = stmt.where(FindingORM.run_id == run_id)
    if status:
        stmt = stmt.where(FindingORM.automated_status == status)
    if severity:
        stmt = stmt.where(FindingORM.severity == severity)
    if tool:
        stmt = stmt.where(FindingORM.tool == tool)
    if rule_id:
        stmt = stmt.where(FindingORM.rule_id == rule_id)
    if human_state:
        stmt = stmt.where(HumanDecisionORM.state == human_state)
    if q:
        needle = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            func.lower(FindingORM.rule_id).like(needle)
            | func.lower(FindingORM.uri).like(needle)
            | func.lower(FindingORM.finding_json).like(needle)
        )
    rows = db.scalars(stmt.limit(limit)).all()
    return [_orm_to_finding_dto(r) for r in rows]


def get_finding_detail(db: Session, finding_pk: str) -> PersistedFindingDTO | None:
    stmt = (
        select(FindingORM)
        .options(selectinload(FindingORM.decision))
        .where(FindingORM.id == finding_pk)
    )
    row = db.scalar(stmt)
    if row is None:
        return None
    return _orm_to_finding_dto(row)


def record_human_decision(
    db: Session,
    finding_pk: str,
    payload: HumanDecisionRequest,
) -> PersistedFindingDTO | None:
    """Persist explicit human sign-off or status override and recompute run approval counts."""
    stmt = (
        select(FindingORM)
        .options(selectinload(FindingORM.decision), selectinload(FindingORM.run))
        .where(FindingORM.id == finding_pk)
    )
    finding_row = db.scalar(stmt)
    if finding_row is None:
        return None

    automated = TriageStatus(finding_row.automated_status)
    if payload.action == "approve":
        state = HumanDecisionState.APPROVED
        decided_status = payload.decided_status or automated
    else:
        if payload.decided_status is None:
            raise ValueError("decided_status is required when overriding automated triage")
        state = HumanDecisionState.OVERRIDDEN
        decided_status = payload.decided_status

    clean_reviewer = payload.reviewer.strip()
    if not clean_reviewer:
        raise ValueError("reviewer name cannot be empty")
    clean_note = redact_secrets(payload.note.strip())[:4000]
    now = datetime.now(UTC)

    decision_row = finding_row.decision
    if decision_row is None:
        decision_row = HumanDecisionORM(
            id=str(uuid.uuid4()),
            finding_pk=finding_row.id,
        )
        db.add(decision_row)

    decision_row.state = state.value
    decision_row.decided_status = decided_status.value
    decision_row.reviewer = clean_reviewer
    decision_row.note = clean_note
    decision_row.decided_at = now
    db.flush()

    # Recompute approved & overridden counts on parent TriageRunORM safely.
    run_decisions = db.scalars(
        select(HumanDecisionORM.state)
        .join(FindingORM, FindingORM.id == HumanDecisionORM.finding_pk)
        .where(FindingORM.run_id == finding_row.run_id)
    ).all()
    finding_row.run.human_approved_count = sum(
        1 for st in run_decisions if st == HumanDecisionState.APPROVED.value
    )
    finding_row.run.human_overridden_count = sum(
        1 for st in run_decisions if st == HumanDecisionState.OVERRIDDEN.value
    )

    db.commit()
    return get_finding_detail(db, finding_pk)


def build_triage_report_from_run(db: Session, run_id: str) -> TriageReport | None:
    detail = get_run_detail(db, run_id)
    if detail is None:
        return None
    results = [
        TriageResult(
            finding=item.finding,
            context=item.context,
            outcome=item.outcome,
            human_decision=item.human_decision,
            ai_summary=item.ai_summary,
            safety_disclaimer=item.safety_disclaimer,
        )
        for item in detail.findings
    ]
    return TriageReport(
        report_id=detail.id,
        sarif_filename=detail.sarif_filename,
        workspace_label=detail.workspace_label,
        reproducibility=detail.reproducibility,
        summary=detail.summary,
        results=results,
        false_positive_disclaimer=detail.false_positive_disclaimer,
    )


def get_verifiers_metadata() -> list[VerifierMetadataDTO]:
    return [
        VerifierMetadataDTO(
            verifier_id=v.verifier_id,
            version=v.version,
            description=v.description,
            supported_rules=list(v.supported_rules),
            cwe_ids=list(v.cwe_ids),
        )
        for v in get_default_verifiers()
    ]


def get_overview_stats(db: Session, benchmark_dir: Path) -> OverviewStatsResponse:
    runs = list_runs(db, limit=10)
    totals = db.execute(
        select(
            func.count(TriageRunORM.id),
            func.coalesce(func.sum(TriageRunORM.total_count), 0),
            func.coalesce(func.sum(TriageRunORM.confirmed_count), 0),
            func.coalesce(func.sum(TriageRunORM.likely_fp_count), 0),
            func.coalesce(func.sum(TriageRunORM.needs_review_count), 0),
            func.coalesce(func.sum(TriageRunORM.not_repro_count), 0),
            func.coalesce(func.sum(TriageRunORM.human_approved_count), 0),
            func.coalesce(func.sum(TriageRunORM.human_overridden_count), 0),
        )
    ).one()

    bench_report: BenchmarkReport = run_benchmark(benchmark_dir)
    return OverviewStatsResponse(
        total_runs=int(totals[0] or 0),
        imported_findings=int(totals[1] or 0),
        confirmed=int(totals[2] or 0),
        likely_false_positive=int(totals[3] or 0),
        needs_review=int(totals[4] or 0),
        not_reproducible=int(totals[5] or 0),
        human_approved=int(totals[6] or 0),
        human_overridden=int(totals[7] or 0),
        recent_runs=runs,
        benchmark_summary=bench_report,
    )


def load_demo_sarif_bytes(benchmark_dir: Path, demo_id: str) -> tuple[bytes, str]:
    demo_files = {
        "semgrep_demo": ("sarif/semgrep_demo.sarif", "semgrep_demo.sarif"),
        "codeql_demo": ("sarif/codeql_demo.sarif", "codeql_demo.sarif"),
    }
    rel_path, filename = demo_files[demo_id]
    sarif_path = (benchmark_dir / rel_path).resolve()
    if not sarif_path.is_file():
        raise FileNotFoundError(f"Demo SARIF file not found: {filename}")
    # Confirm JSON parses cleanly before triage
    json.loads(sarif_path.read_text(encoding="utf-8"))
    return sarif_path.read_bytes(), filename
