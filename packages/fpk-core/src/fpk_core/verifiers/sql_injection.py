"""Deterministic SQL Injection verifier (pure AST, zero code execution)."""

from __future__ import annotations

import ast
from pathlib import Path

from fpk_core.models import (
    EvidenceRecord,
    NormalizedFinding,
    SourceContext,
    TriageStatus,
    VerificationOutcome,
)
from fpk_core.verifiers.base import (
    ExprKind,
    RuleVerifier,
    classify_expr,
    collect_local_assignments,
    find_calls_on_lines,
    find_enclosing_function,
    get_call_name,
    get_function_param_names,
    has_kwargs_unpacking,
)

_SQL_SINKS = {
    "execute",
    "executemany",
    "executescript",
    "raw",
    "execute_sql",
    "mogrify",
    "text",
}


class SqlInjectionVerifier(RuleVerifier):
    """Distinguishes dynamic SQL formatting from parameterized or static queries."""

    verifier_id = "sql_injection_ast"
    version = "0.1.0"
    description = (
        "Verifies SQL execution sinks via AST inspection: detects f-strings, +, %, and .format() "
        "SQL construction vs. static SQL literals with bound parameter arguments."
    )
    supported_rules = (
        "python.lang.security.audit.formatted-sql-query",
        "python.sqlalchemy.security.audit.avoid-sqlalchemy-text",
        "py/sql-injection",
        "B608",
    )
    cwe_ids = ("CWE-89",)

    def can_verify(self, finding: NormalizedFinding) -> bool:
        rid = finding.rule_id.lower()
        return "sql" in rid or "b608" in rid or "CWE-89" in finding.cwe_ids

    def verify(
        self,
        finding: NormalizedFinding,
        context: SourceContext,
        full_source: str | None,
        workspace_root: Path,
    ) -> VerificationOutcome:
        tree = None
        if full_source is not None:
            try:
                tree = ast.parse(full_source)
            except SyntaxError:
                tree = None

        if tree is None:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale="Unable to parse target Python file into AST for SQL verification.",
                refusal_reason="Source file missing or contains non-parseable Python syntax.",
            )

        calls = find_calls_on_lines(tree, finding.start_line, finding.end_line)
        sink_calls = [c for c in calls if get_call_name(c).split(".")[-1] in _SQL_SINKS]
        if not sink_calls:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=(
                    "No direct SQL sink call (.execute / text / raw) found on flagged line; "
                    "refusing to guess."
                ),
                refusal_reason="Dynamic indirection or non-standard SQL wrapper on target line.",
                evidence=[
                    EvidenceRecord(
                        kind="refusal",
                        verifier_id=self.verifier_id,
                        summary="No recognized SQL execution sink on flagged line.",
                        line=finding.start_line,
                    )
                ],
            )

        func = find_enclosing_function(tree, finding.start_line)
        scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.Module = func if func else tree
        bindings = collect_local_assignments(scope, finding.end_line)
        params = get_function_param_names(func)

        # Pick the primary execution call (prefer execute/raw over inner text() if nested).
        target_call = next(
            (c for c in sink_calls if get_call_name(c).split(".")[-1] != "text"),
            sink_calls[0],
        )
        call_name = get_call_name(target_call)

        if has_kwargs_unpacking(target_call):
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"Call `{call_name}` uses *args/**kwargs unpacking; refusing to guess.",
                refusal_reason=(
                    "Argument unpacking prevents deterministic SQL parameter verification."
                ),
                evidence=[
                    EvidenceRecord(
                        kind="refusal",
                        verifier_id=self.verifier_id,
                        summary="Starred *args/**kwargs unpacking in SQL sink call.",
                        line=target_call.lineno,
                        symbol=call_name,
                    )
                ],
            )

        if not target_call.args:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"Call `{call_name}` has no positional query argument to inspect.",
                refusal_reason="SQL query passed via unsupported keyword or dynamic signature.",
            )

        query_expr = target_call.args[0]

        # Handle sqlalchemy pattern: session.execute(text(q), params) or text(q).bindparams(...)
        unwrapped_text_call: ast.Call | None = None
        if isinstance(query_expr, ast.Call):
            q_name = get_call_name(query_expr)
            if q_name.split(".")[-1] == "text" and query_expr.args:
                unwrapped_text_call = query_expr
                query_expr = query_expr.args[0]
            elif (
                isinstance(query_expr.func, ast.Attribute)
                and query_expr.func.attr == "bindparams"
                and isinstance(query_expr.func.value, ast.Call)
                and get_call_name(query_expr.func.value).split(".")[-1] == "text"
                and query_expr.func.value.args
            ):
                unwrapped_text_call = query_expr.func.value
                query_expr = query_expr.func.value.args[0]

        expr_kind = classify_expr(query_expr, bindings, params)

        if expr_kind == ExprKind.DYNAMIC_LOCAL:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.CONFIRMED,
                confidence="deterministic",
                rationale=(
                    f"Confirmed dynamic string interpolation/concatenation reaches `{call_name}` "
                    "without parameterized binding."
                ),
                evidence=[
                    EvidenceRecord(
                        kind="ast_sink",
                        verifier_id=self.verifier_id,
                        summary=f"Dynamic SQL expression passed directly to `{call_name}`.",
                        line=target_call.lineno,
                        symbol=call_name,
                        details={"expr_kind": expr_kind.value},
                    )
                ],
            )

        if expr_kind == ExprKind.CONSTANT:
            has_params = (
                len(target_call.args) >= 2
                or bool(target_call.keywords)
                or (
                    unwrapped_text_call is not None
                    and isinstance(target_call.args[0], ast.Call)
                    and isinstance(target_call.args[0].func, ast.Attribute)
                    and target_call.args[0].func.attr == "bindparams"
                )
            )
            detail_msg = (
                "Static SQL template string with bound parameter arguments."
                if has_params
                else "Static SQL constant string with no variable interpolation."
            )
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.LIKELY_FALSE_POSITIVE,
                confidence="deterministic",
                rationale=f"Deterministic AST check on `{call_name}` found {detail_msg}",
                evidence=[
                    EvidenceRecord(
                        kind="sanitization",
                        verifier_id=self.verifier_id,
                        summary=detail_msg,
                        line=target_call.lineno,
                        symbol=call_name,
                        details={"parameterized": has_params, "expr_kind": expr_kind.value},
                    )
                ],
            )

        return VerificationOutcome(
            verifier_id=self.verifier_id,
            verifier_version=self.version,
            status=TriageStatus.NEEDS_REVIEW,
            confidence="refused",
            rationale=(
                f"SQL query argument to `{call_name}` originates from an external helper, "
                "attribute, or indirect variable outside local scope; refusing to guess."
            ),
            refusal_reason=(
                "Cross-file or indirect SQL construction cannot be proven safe statically."
            ),
            evidence=[
                EvidenceRecord(
                    kind="refusal",
                    verifier_id=self.verifier_id,
                    summary=f"Unresolved indirect SQL expression passed to `{call_name}`.",
                    line=target_call.lineno,
                    symbol=call_name,
                    details={"expr_kind": expr_kind.value},
                )
            ],
        )
