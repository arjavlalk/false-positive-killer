"""Deterministic Path Traversal verifier (pure AST, zero code execution)."""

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
)

_PATH_SINKS = {
    "open",
    "Path",
    "join",
    "read_text",
    "read_bytes",
    "write_text",
    "write_bytes",
    "send_file",
    "send_from_directory",
    "copy",
    "copyfile",
}


def _has_containment_guard(
    func: ast.FunctionDef | ast.AsyncFunctionDef | None,
    sink_line: int,
) -> tuple[bool, bool, str]:
    """Check whether enclosing function canonicalizes paths AND enforces containment before sink.

    Returns (has_canonicalize, has_boundary_check, explanation).
    """
    if func is None:
        return (False, False, "No enclosing function scope for path containment check.")

    canonicalized = False
    boundary_checked = False
    basename_only = False

    for node in ast.walk(func):
        node_line = getattr(node, "lineno", sink_line + 1)
        if node_line > sink_line:
            continue

        if isinstance(node, ast.Call):
            name = get_call_name(node)
            tail = name.split(".")[-1]
            if tail in {"resolve", "realpath", "abspath"}:
                canonicalized = True
            elif tail in {"is_relative_to", "commonpath"}:
                boundary_checked = True
            elif tail == "basename":
                basename_only = True
            elif tail == "startswith":
                # Check inside an If guard condition (e.g. if not target.startswith(...): raise)
                boundary_checked = True

    if basename_only:
        return (True, True, "os.path.basename() strips directory traversal segments.")
    if canonicalized and boundary_checked:
        return (
            True,
            True,
            "Path canonicalized (resolve/realpath) and bounded via is_relative_to/commonpath.",
        )
    if canonicalized and not boundary_checked:
        return (
            True,
            False,
            "Canonicalized via resolve/realpath, but missing is_relative_to/commonpath guard.",
        )
    return (False, False, "No path canonicalization or containment boundary check found.")


def _has_external_helper_call(expr: ast.expr) -> bool:
    """Return True when path expression invokes a non-stdlib helper function."""
    for node in ast.walk(expr):
        if isinstance(node, ast.Call):
            name = get_call_name(node)
            tail = name.split(".")[-1]
            if tail not in {"Path", "join", "resolve", "realpath", "abspath", "basename", "str"}:
                return True
    return False


class PathTraversalVerifier(RuleVerifier):
    """Distinguishes unguarded path joins/opens from canonicalized + bounded path access."""

    verifier_id = "path_traversal_ast"
    version = "0.1.0"
    description = (
        "Verifies path operations via AST inspection: confirms missing resolve() + "
        "is_relative_to()/commonpath() boundary checks vs. properly guarded path resolution."
    )
    supported_rules = (
        "python.lang.security.audit.path-traversal",
        "python.flask.security.injection.path-traversal-open",
        "py/path-injection",
    )
    cwe_ids = ("CWE-22", "CWE-23", "CWE-36")

    def can_verify(self, finding: NormalizedFinding) -> bool:
        rid = finding.rule_id.lower()
        return (
            "path-traversal" in rid
            or "path-injection" in rid
            or "traversal" in rid
            or any(cwe in finding.cwe_ids for cwe in self.cwe_ids)
        )

    def verify(
        self,
        finding: NormalizedFinding,
        context: SourceContext,
        full_source: str | None,
        workspace_root: Path,
    ) -> VerificationOutcome:
        if full_source is None:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale="Source text unavailable for path-traversal AST analysis.",
                refusal_reason="Missing source context.",
            )

        try:
            tree = ast.parse(full_source)
        except SyntaxError:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale="Target source contains invalid Python syntax.",
                refusal_reason="SyntaxError during AST parse.",
            )

        func = find_enclosing_function(tree, finding.start_line)
        scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.Module = func if func else tree
        bindings = collect_local_assignments(scope, finding.end_line)
        params = get_function_param_names(func)

        calls = find_calls_on_lines(tree, finding.start_line, finding.end_line)
        path_calls = [c for c in calls if get_call_name(c).split(".")[-1] in _PATH_SINKS]

        # Also inspect binary `/` Path division on target line (e.g. `target = base_dir / filename`)
        binop_exprs: list[ast.BinOp] = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Div)
            and node.lineno <= finding.end_line
            and (node.end_lineno or node.lineno) >= finding.start_line
        ]

        if not path_calls and not binop_exprs:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale="No recognized file or path sink found on flagged line.",
                refusal_reason="Indirect or custom file helper on target line.",
            )

        # Inspect path expression passed to sink
        inspected_expr: ast.expr | None = None
        sink_label = "path_op"
        sink_line = finding.start_line
        if path_calls:
            c = path_calls[0]
            sink_label = get_call_name(c)
            sink_line = c.lineno
            if c.args:
                inspected_expr = c.args[0]
            elif isinstance(c.func, ast.Attribute):
                inspected_expr = c.func.value
        elif binop_exprs:
            inspected_expr = binop_exprs[0].right
            sink_label = "Path.__truediv__"
            sink_line = binop_exprs[0].lineno

        if inspected_expr is None:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"Unable to extract path argument for `{sink_label}`.",
                refusal_reason="Empty or dynamic signature at path sink.",
            )

        # Check if path expression or its local variable chain uses an external helper
        if _has_external_helper_call(inspected_expr):
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=(
                    f"Path expression at `{sink_label}` calls an external/custom helper that "
                    "cannot be verified without interprocedural analysis."
                ),
                refusal_reason="Custom path sanitizer/builder outside local AST scope.",
            )

        if isinstance(inspected_expr, ast.Name) and inspected_expr.id in bindings:
            latest_val = bindings[inspected_expr.id][-1]
            if _has_external_helper_call(latest_val):
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.NEEDS_REVIEW,
                    confidence="refused",
                    rationale=(
                        f"Variable `{inspected_expr.id}` is produced by an external helper call; "
                        "refusing to assume containment."
                    ),
                    refusal_reason=(
                        "Cross-function path helper cannot be verified intraprocedurally."
                    ),
                )

        has_canon, has_guard, guard_msg = _has_containment_guard(func, sink_line)
        if has_canon and has_guard:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.LIKELY_FALSE_POSITIVE,
                confidence="deterministic",
                rationale=f"Deterministic check at `{sink_label}`: {guard_msg}",
                evidence=[
                    EvidenceRecord(
                        kind="sanitization",
                        verifier_id=self.verifier_id,
                        summary=guard_msg,
                        line=sink_line,
                        symbol=sink_label,
                    )
                ],
            )

        # Classify path expression, unwrapping stdlib join/Path builders cleanly.
        expr_kind = classify_expr(inspected_expr, bindings, params)
        if isinstance(inspected_expr, ast.Call) and get_call_name(inspected_expr).split(".")[
            -1
        ] in {"join", "Path"}:
            arg_kinds = [classify_expr(a, bindings, params) for a in inspected_expr.args]
            if any(k == ExprKind.DYNAMIC_LOCAL for k in arg_kinds):
                expr_kind = ExprKind.DYNAMIC_LOCAL
            elif any(k == ExprKind.AMBIGUOUS_INDIRECTION for k in arg_kinds):
                expr_kind = ExprKind.AMBIGUOUS_INDIRECTION
            elif arg_kinds and all(k == ExprKind.CONSTANT for k in arg_kinds):
                expr_kind = ExprKind.CONSTANT

        if expr_kind == ExprKind.CONSTANT and not binop_exprs:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.LIKELY_FALSE_POSITIVE,
                confidence="deterministic",
                rationale=f"`{sink_label}` accesses a constant literal path.",
                evidence=[
                    EvidenceRecord(
                        kind="sanitization",
                        verifier_id=self.verifier_id,
                        summary="Constant literal path argument.",
                        line=sink_line,
                        symbol=sink_label,
                    )
                ],
            )

        # Check multi-arg join like os.path.join(base, user_file) or Path(base) / user_file
        if (
            expr_kind == ExprKind.DYNAMIC_LOCAL
            or (path_calls and get_call_name(path_calls[0]).endswith("join"))
            or binop_exprs
        ):
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.CONFIRMED,
                confidence="deterministic",
                rationale=(
                    f"Confirmed dynamic path reaches `{sink_label}` without prior "
                    "resolve()/realpath() + is_relative_to()/commonpath() boundary check."
                ),
                evidence=[
                    EvidenceRecord(
                        kind="ast_sink",
                        verifier_id=self.verifier_id,
                        summary=guard_msg,
                        line=sink_line,
                        symbol=sink_label,
                    )
                ],
            )

        return VerificationOutcome(
            verifier_id=self.verifier_id,
            verifier_version=self.version,
            status=TriageStatus.NEEDS_REVIEW,
            confidence="refused",
            rationale=(
                f"Path origin at `{sink_label}` is indirect and lacks explicit containment guard."
            ),
            refusal_reason="Unresolved path provenance.",
        )
