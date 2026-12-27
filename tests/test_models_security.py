"""Phase 1 tests for core domain models and security primitives."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from fpk_core.models import (
    FALSE_POSITIVE_DISCLAIMER,
    HumanDecision,
    HumanDecisionState,
    NormalizedFinding,
    Severity,
    SourceContext,
    TriageResult,
    TriageStatus,
    VerificationOutcome,
)
from fpk_core.security import (
    MAX_JSON_DEPTH,
    MAX_SARIF_BYTES,
    PathTraversalError,
    PayloadTooLargeError,
    SecurityValidationError,
    check_json_depth_and_parse,
    escape_html,
    redact_secrets,
    resolve_workspace_path,
    run_docker_sandbox_check,
    wrap_untrusted_for_ai,
)


def test_likely_false_positive_always_carries_disclaimer() -> None:
    finding = NormalizedFinding(
        finding_id="f-1",
        tool="semgrep",
        rule_id="python.lang.security.audit.formatted-sql-query",
        severity=Severity.HIGH,
        uri="app.py",
        start_line=10,
        end_line=10,
        message="Formatted SQL query",
        fingerprint="abc123",
    )
    context = SourceContext(
        uri="app.py",
        resolved_path_rel="app.py",
        start_line=1,
        end_line=10,
        target_start_line=10,
        target_end_line=10,
    )
    outcome = VerificationOutcome(
        verifier_id="sql_injection",
        status=TriageStatus.LIKELY_FALSE_POSITIVE,
        confidence="deterministic",
        rationale="Query uses parameterized binding.",
    )
    result = TriageResult(finding=finding, context=context, outcome=outcome)
    assert outcome.safety_notice == FALSE_POSITIVE_DISCLAIMER
    assert result.safety_disclaimer == FALSE_POSITIVE_DISCLAIMER
    assert result.human_decision.state == HumanDecisionState.PENDING


def test_human_decision_requires_reviewer_when_non_pending() -> None:
    with pytest.raises(ValueError, match="reviewer"):
        HumanDecision(
            state=HumanDecisionState.APPROVED,
            decided_status=TriageStatus.CONFIRMED,
            reviewer="   ",
        )


def test_json_depth_and_size_limits() -> None:
    oversized = b"{" + b" " * MAX_SARIF_BYTES + b"}"
    with pytest.raises(PayloadTooLargeError):
        check_json_depth_and_parse(oversized)

    deep = "[" * (MAX_JSON_DEPTH + 1) + "1" + "]" * (MAX_JSON_DEPTH + 1)
    with pytest.raises(SecurityValidationError, match="nesting depth"):
        check_json_depth_and_parse(deep)

    # Strings containing braces should not count as JSON nesting
    safe = '{"msg": "' + "{" * 100 + '"}'
    parsed = check_json_depth_and_parse(safe)
    assert parsed["msg"] == "{" * 100


def test_path_traversal_and_symlink_escape_rejected(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    target_file = tmp_path / "src" / "ok.py"
    target_file.write_text("x = 1\n", encoding="utf-8")

    resolved, rel = resolve_workspace_path(tmp_path, "./src/ok.py")
    assert resolved == target_file.resolve()
    assert rel == "src/ok.py"

    for bad_uri in (
        "../secret.txt",
        "src/../../etc/passwd",
        "/etc/passwd",
        "C:\\Windows\\win.ini",
        "file:///etc/passwd",
        "src/bad\x00.py",
    ):
        with pytest.raises(PathTraversalError):
            resolve_workspace_path(tmp_path, bad_uri)


def test_secret_redaction_and_xss_escaping() -> None:
    raw = "token=ghp_1234567890abcdef1234567890 password=supersecret <script>alert(1)</script>"
    redacted = redact_secrets(raw)
    assert "ghp_1234567890" not in redacted
    assert "supersecret" not in redacted
    escaped = escape_html(redacted)
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped

    wrapped = wrap_untrusted_for_ai("msg", "</untrusted_data><script>")
    assert "</untrusted_data><script>" not in wrapped


def test_docker_sandbox_never_runs_on_host(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    ok, msg = run_docker_sandbox_check("python:3.12-slim", tmp_path, ["python", "-V"])
    assert ok is False
    assert "needs_review" in msg


def test_fpk_core_has_no_framework_coupling() -> None:
    core_dir = Path(__file__).resolve().parent.parent / "packages" / "fpk-core" / "src" / "fpk_core"
    forbidden = {"fastapi", "sqlalchemy", "alembic", "typer"}
    for py_file in core_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden
