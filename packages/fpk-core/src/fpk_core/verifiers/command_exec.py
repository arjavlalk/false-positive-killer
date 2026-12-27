"""Deterministic Command Execution verifier (pure AST, zero code execution)."""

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
    get_keyword_arg,
    has_kwargs_unpacking,
)

_SUBPROCESS_CALLS = {
    "subprocess.run",
    "subprocess.Popen",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
}
_SHELL_ONLY_CALLS = {
    "os.system",
    "os.popen",
    "asyncio.create_subprocess_shell",
}
_SHELL_EXECUTABLES = {"sh", "/bin/sh", "bash", "/bin/bash", "cmd", "cmd.exe", "powershell", "pwsh"}


class CommandExecVerifier(RuleVerifier):
    """Distinguishes shell=True / dynamic shell execution from shell=False argument lists."""

    verifier_id = "command_execution_ast"
    version = "0.1.0"
    description = (
        "Verifies subprocess and os command sinks via AST inspection: flags shell=True or "
        "os.system with dynamic input while recognizing shell=False constant-executable lists."
    )
    supported_rules = (
        "python.lang.security.audit.subprocess-shell-true",
        "python.lang.security.audit.dangerous-subprocess-use",
        "py/command-line-injection",
        "B602",
        "B603",
        "B605",
    )
    cwe_ids = ("CWE-78", "CWE-77")

    def can_verify(self, finding: NormalizedFinding) -> bool:
        rid = finding.rule_id.lower()
        return (
            "subprocess" in rid
            or "command" in rid
            or "shell-true" in rid
            or "os-system" in rid
            or "b602" in rid
            or "b603" in rid
            or "b605" in rid
            or "CWE-78" in finding.cwe_ids
            or "CWE-77" in finding.cwe_ids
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
                rationale="Source text unavailable for command-execution AST analysis.",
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

        calls = find_calls_on_lines(tree, finding.start_line, finding.end_line)
        sink_calls = [
            c
            for c in calls
            if get_call_name(c) in _SUBPROCESS_CALLS or get_call_name(c) in _SHELL_ONLY_CALLS
        ]
        if not sink_calls:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale="No direct subprocess or os.system/popen sink found on flagged line.",
                refusal_reason="Dynamic callable or wrapper hides command sink.",
            )

        target_call = sink_calls[0]
        call_name = get_call_name(target_call)
        func = find_enclosing_function(tree, finding.start_line)
        scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.Module = func if func else tree
        bindings = collect_local_assignments(scope, finding.end_line)
        params = get_function_param_names(func)

        if has_kwargs_unpacking(target_call):
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"Call `{call_name}` uses *args/**kwargs unpacking; refusing to guess.",
                refusal_reason="Unpacked **kwargs could supply shell=True dynamically.",
                evidence=[
                    EvidenceRecord(
                        kind="refusal",
                        verifier_id=self.verifier_id,
                        summary="Call contains **kwargs or *args unpacking.",
                        line=target_call.lineno,
                        symbol=call_name,
                    )
                ],
            )

        if not target_call.args:
            cmd_expr = get_keyword_arg(target_call, "args")
        else:
            cmd_expr = target_call.args[0]

        if cmd_expr is None:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"No command argument resolved for `{call_name}`.",
                refusal_reason="Command argument not provided positionally or as `args=`.",
            )

        # Resolve local variable alias if cmd_expr is a simple Name
        resolved_cmd = cmd_expr
        if isinstance(cmd_expr, ast.Name) and cmd_expr.id in bindings:
            resolved_cmd = bindings[cmd_expr.id][-1]

        expr_kind = classify_expr(cmd_expr, bindings, params)

        if call_name in _SHELL_ONLY_CALLS:
            if expr_kind == ExprKind.DYNAMIC_LOCAL:
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.CONFIRMED,
                    confidence="deterministic",
                    rationale=f"`{call_name}` invokes a system shell with dynamic input.",
                    evidence=[
                        EvidenceRecord(
                            kind="ast_sink",
                            verifier_id=self.verifier_id,
                            summary=f"Dynamic command passed to shell-executing `{call_name}`.",
                            line=target_call.lineno,
                            symbol=call_name,
                        )
                    ],
                )
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=(
                    f"`{call_name}` always invokes a shell; even static or indirect input requires "
                    "human review before dismissal."
                ),
                refusal_reason=(
                    "Shell-invoking API should be replaced with subprocess(..., shell=False)."
                ),
            )

        # subprocess.* inspection
        shell_kw = get_keyword_arg(target_call, "shell")
        shell_enabled: bool | None = False
        if shell_kw is not None:
            if isinstance(shell_kw, ast.Constant) and isinstance(shell_kw.value, bool):
                shell_enabled = shell_kw.value
            else:
                shell_enabled = None  # dynamic shell= flag!

        if shell_enabled is None:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"`{call_name}` receives non-constant `shell=` keyword argument.",
                refusal_reason="Dynamic `shell=` value cannot be statically verified.",
            )

        if shell_enabled is True:
            if expr_kind == ExprKind.DYNAMIC_LOCAL:
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.CONFIRMED,
                    confidence="deterministic",
                    rationale=f"`{call_name}(..., shell=True)` executes a dynamic command string.",
                    evidence=[
                        EvidenceRecord(
                            kind="ast_sink",
                            verifier_id=self.verifier_id,
                            summary="shell=True combined with dynamic command expression.",
                            line=target_call.lineno,
                            symbol=call_name,
                            details={"shell": True, "expr_kind": expr_kind.value},
                        )
                    ],
                )
            if expr_kind == ExprKind.CONSTANT:
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.NEEDS_REVIEW,
                    confidence="refused",
                    rationale=(
                        f"`{call_name}` has `shell=True` with constant literal; review whether "
                        "shell=False can be used instead."
                    ),
                    refusal_reason="shell=True remains enabled even with literal argument.",
                )
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"`{call_name}` uses `shell=True` with indirect command origin.",
                refusal_reason="Indirect command passed to shell=True.",
            )

        # shell=False path
        if isinstance(resolved_cmd, (ast.List, ast.Tuple)) and resolved_cmd.elts:
            first_elt = resolved_cmd.elts[0]
            if isinstance(first_elt, ast.Constant) and isinstance(first_elt.value, str):
                exe = first_elt.value.strip()
                if exe in _SHELL_EXECUTABLES:
                    return VerificationOutcome(
                        verifier_id=self.verifier_id,
                        verifier_version=self.version,
                        status=TriageStatus.CONFIRMED,
                        confidence="deterministic",
                        rationale=(
                            f"`{call_name}` invokes shell executable `{exe}` directly via list."
                        ),
                        evidence=[
                            EvidenceRecord(
                                kind="ast_sink",
                                verifier_id=self.verifier_id,
                                summary=f"Direct shell binary `{exe}` invoked in argv list.",
                                line=target_call.lineno,
                                symbol=call_name,
                            )
                        ],
                    )
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.LIKELY_FALSE_POSITIVE,
                    confidence="deterministic",
                    rationale=(
                        f"`{call_name}` uses `shell=False` with argv list and constant non-shell "
                        f"executable `{exe}` (prevents shell injection; review CLI flags)."
                    ),
                    evidence=[
                        EvidenceRecord(
                            kind="sanitization",
                            verifier_id=self.verifier_id,
                            summary=f"shell=False argv list starting with literal `{exe}`.",
                            line=target_call.lineno,
                            symbol=call_name,
                            details={"shell": False, "executable": exe},
                        )
                    ],
                )

        if expr_kind == ExprKind.CONSTANT:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.LIKELY_FALSE_POSITIVE,
                confidence="deterministic",
                rationale=f"`{call_name}` uses `shell=False` with constant command specification.",
                evidence=[
                    EvidenceRecord(
                        kind="sanitization",
                        verifier_id=self.verifier_id,
                        summary="shell=False with constant command.",
                        line=target_call.lineno,
                        symbol=call_name,
                    )
                ],
            )

        return VerificationOutcome(
            verifier_id=self.verifier_id,
            verifier_version=self.version,
            status=TriageStatus.NEEDS_REVIEW,
            confidence="refused",
            rationale=(
                f"`{call_name}` runs with `shell=False` but command list/executable originates "
                "from an external or dynamic variable; refusing to guess."
            ),
            refusal_reason="Command executable cannot be verified as a constant non-shell binary.",
        )
