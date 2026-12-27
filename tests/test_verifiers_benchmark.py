"""Phase 3 tests for AST verifiers, AI non-authority guardrail, and benchmark runner."""

from __future__ import annotations

from pathlib import Path

import pytest

from fpk_core.ai import summarize_evidence_only
from fpk_core.benchmark import run_benchmark
from fpk_core.engine import TriageEngine
from fpk_core.models import (
    NormalizedFinding,
    Severity,
    SourceContext,
    TriageResult,
    TriageStatus,
    VerificationOutcome,
)


def test_paired_benchmark_suite_runs_cleanly_with_real_metrics() -> None:
    benchmark_dir = Path(__file__).resolve().parent.parent / "examples" / "benchmarks"
    report = run_benchmark(benchmark_dir)

    assert report.metrics.total_cases == 20
    assert report.metrics.passed_cases == 20
    assert report.metrics.true_positives == 8
    assert report.metrics.true_negatives == 8
    assert report.metrics.false_positives == 0
    assert report.metrics.false_negatives == 0
    assert report.metrics.expected_refusals_caught == 4
    assert report.metrics.unexpected_refusals == 0
    assert report.metrics.precision == 1.0
    assert report.metrics.recall == 1.0
    assert report.metrics.refusal_rate == 0.2
    assert all(c.passed for c in report.cases)


def test_unregistered_rule_returns_needs_review(tmp_path: Path) -> None:
    target = tmp_path / "sample.py"
    target.write_text("x = 1\n", encoding="utf-8")

    engine = TriageEngine()
    finding = NormalizedFinding(
        finding_id="custom-1",
        tool="semgrep",
        rule_id="custom.unknown.rule",
        severity=Severity.LOW,
        uri="sample.py",
        start_line=1,
        end_line=1,
        message="Unknown check",
        fingerprint="fp-custom",
    )
    result, _ = engine.triage_finding(finding, tmp_path)
    assert result.outcome.status == TriageStatus.NEEDS_REVIEW
    assert result.outcome.confidence == "refused"


def test_ai_guardrail_disabled_by_default_and_blocks_unauthorized_external(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = TriageResult(
        finding=NormalizedFinding(
            finding_id="f-ai",
            tool="semgrep",
            rule_id="python.lang.security.audit.formatted-sql-query",
            severity=Severity.HIGH,
            uri="app.py",
            start_line=1,
            end_line=1,
            message="SQL formatting",
            fingerprint="fp-ai",
        ),
        context=SourceContext(
            uri="app.py",
            resolved_path_rel="app.py",
            start_line=1,
            end_line=1,
            target_start_line=1,
            target_end_line=1,
        ),
        outcome=VerificationOutcome(
            verifier_id="sql_injection_ast",
            status=TriageStatus.CONFIRMED,
            confidence="deterministic",
            rationale="Confirmed f-string SQL.",
        ),
    )

    monkeypatch.delenv("FPK_AI_MODE", raising=False)
    assert summarize_evidence_only(result) is None

    monkeypatch.setenv("FPK_AI_MODE", "external")
    monkeypatch.setenv("FPK_AI_ENDPOINT", "https://api.example.com/v1/chat/completions")
    monkeypatch.delenv("FPK_ALLOW_EXTERNAL_AI", raising=False)
    with pytest.raises(PermissionError, match="FPK_ALLOW_EXTERNAL_AI=true"):
        summarize_evidence_only(result)

    monkeypatch.setenv("FPK_AI_MODE", "local")
    monkeypatch.setenv("FPK_AI_ENDPOINT", "https://remote.attacker.invalid/v1")
    with pytest.raises(PermissionError, match="loopback"):
        summarize_evidence_only(result)
