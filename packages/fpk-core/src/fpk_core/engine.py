"""Core triage orchestrator tying SARIF import, safe context loading, and verifiers together."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path

from fpk_core.ai import get_ai_mode, summarize_evidence_only
from fpk_core.context import load_source_context
from fpk_core.models import (
    FPK_VERSION,
    EvidenceRecord,
    HumanDecisionState,
    NormalizedFinding,
    ReproducibilityMetadata,
    TriageReport,
    TriageResult,
    TriageStatus,
    TriageSummaryCounts,
    VerificationOutcome,
)
from fpk_core.sarif import parse_sarif
from fpk_core.security import MAX_JSON_DEPTH, MAX_SARIF_BYTES
from fpk_core.verifiers import RuleVerifier, get_default_verifiers


def compute_summary_counts(results: list[TriageResult]) -> TriageSummaryCounts:
    """Compute exact summary counts across triage results."""
    counts = TriageSummaryCounts(total=len(results))
    for item in results:
        status = item.outcome.status
        if status == TriageStatus.CONFIRMED:
            counts.confirmed += 1
        elif status == TriageStatus.LIKELY_FALSE_POSITIVE:
            counts.likely_false_positive += 1
        elif status == TriageStatus.NEEDS_REVIEW:
            counts.needs_review += 1
        elif status == TriageStatus.NOT_REPRODUCIBLE:
            counts.not_reproducible += 1

        if item.human_decision.state == HumanDecisionState.APPROVED:
            counts.human_approved += 1
        elif item.human_decision.state == HumanDecisionState.OVERRIDDEN:
            counts.human_overridden += 1
        else:
            counts.human_pending += 1
    return counts


class TriageEngine:
    """Deterministic SARIF triage and verification engine."""

    def __init__(self, verifiers: list[RuleVerifier] | None = None) -> None:
        self.verifiers: list[RuleVerifier] = (
            verifiers if verifiers is not None else get_default_verifiers()
        )

    def _select_verifier(self, finding: NormalizedFinding) -> RuleVerifier | None:
        for verifier in self.verifiers:
            if verifier.can_verify(finding):
                return verifier
        return None

    def triage_finding(
        self,
        finding: NormalizedFinding,
        workspace_root: Path,
        context_window: int = 8,
    ) -> tuple[TriageResult, str | None]:
        """Verify a single normalized finding against workspace_root safely."""
        context, full_source = load_source_context(
            workspace_root=workspace_root,
            uri=finding.uri,
            target_start_line=finding.start_line,
            target_end_line=finding.end_line,
            window=context_window,
        )

        if context.read_error is not None:
            outcome = VerificationOutcome(
                verifier_id="context_loader",
                verifier_version=FPK_VERSION,
                status=TriageStatus.NOT_REPRODUCIBLE,
                confidence="deterministic",
                rationale=context.read_error,
                evidence=[
                    EvidenceRecord(
                        kind="context_missing",
                        verifier_id="context_loader",
                        summary=context.read_error,
                        line=finding.start_line,
                    )
                ],
            )
            result = TriageResult(finding=finding, context=context, outcome=outcome)
            return result, context.file_sha256

        verifier = self._select_verifier(finding)
        if verifier is None:
            outcome = VerificationOutcome(
                verifier_id="unregistered_rule",
                verifier_version=FPK_VERSION,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=(
                    f"No deterministic verifier registered for rule `{finding.rule_id}`; "
                    "human review required."
                ),
                refusal_reason=f"Unsupported rule_id: {finding.rule_id}",
                evidence=[
                    EvidenceRecord(
                        kind="refusal",
                        verifier_id="unregistered_rule",
                        summary=f"No verifier matched rule `{finding.rule_id}`.",
                        line=finding.start_line,
                    )
                ],
            )
        else:
            outcome = verifier.verify(
                finding=finding,
                context=context,
                full_source=full_source,
                workspace_root=workspace_root,
            )

        result = TriageResult(finding=finding, context=context, outcome=outcome)
        ai_note = summarize_evidence_only(result)
        if ai_note is not None:
            result = result.model_copy(update={"ai_summary": ai_note})
        return result, context.file_sha256

    def triage_sarif(
        self,
        sarif_payload: bytes | str,
        workspace_root: Path,
        sarif_filename: str = "scan.sarif",
        command: str = "fpk triage",
        workspace_label: str | None = None,
        context_window: int = 8,
        max_bytes: int = MAX_SARIF_BYTES,
        max_depth: int = MAX_JSON_DEPTH,
    ) -> TriageReport:
        """Parse SARIF 2.1.0, safely inspect workspace context, verify, and build TriageReport."""
        findings, sarif_sha256, tool_name, tool_version = parse_sarif(
            sarif_payload, max_bytes=max_bytes, max_depth=max_depth
        )

        results: list[TriageResult] = []
        source_hashes: dict[str, str] = {}
        for finding in findings:
            res, file_hash = self.triage_finding(
                finding=finding,
                workspace_root=workspace_root,
                context_window=context_window,
            )
            results.append(res)
            if file_hash is not None:
                source_hashes[res.context.resolved_path_rel] = file_hash

        repro = ReproducibilityMetadata(
            fpk_version=FPK_VERSION,
            tool_name=tool_name,
            tool_version=tool_version,
            command=command,
            sarif_sha256=sarif_sha256,
            source_hashes=dict(sorted(source_hashes.items())),
            verifier_versions={v.verifier_id: v.version for v in self.verifiers},
            ai_mode=get_ai_mode(),
            executed_at=datetime.now(UTC),
        )

        return TriageReport(
            report_id=str(uuid.uuid4()),
            sarif_filename=Path(sarif_filename).name or "scan.sarif",
            workspace_label=workspace_label or workspace_root.name or "workspace",
            reproducibility=repro,
            summary=compute_summary_counts(results),
            results=results,
        )
