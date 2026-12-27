"""Base interface and pure-AST intraprocedural analysis helpers for rule verifiers."""

from __future__ import annotations

import ast
from abc import ABC, abstractmethod
from enum import StrEnum
from pathlib import Path

from fpk_core.models import (
    FPK_VERSION,
    NormalizedFinding,
    SourceContext,
    VerificationOutcome,
)


class ExprKind(StrEnum):
    """Static classification of an AST expression within a function scope."""

    CONSTANT = "constant"
    DYNAMIC_LOCAL = "dynamic_local"
    AMBIGUOUS_INDIRECTION = "ambiguous_indirection"


class RuleVerifier(ABC):
    """Plugin interface for deterministic rule-specific verification."""

    verifier_id: str
    version: str = FPK_VERSION
    description: str
    supported_rules: tuple[str, ...]
    cwe_ids: tuple[str, ...]

    @abstractmethod
    def can_verify(self, finding: NormalizedFinding) -> bool:
        """Return True if this verifier supports the normalized finding."""

    @abstractmethod
    def verify(
        self,
        finding: NormalizedFinding,
        context: SourceContext,
        full_source: str | None,
        workspace_root: Path,
    ) -> VerificationOutcome:
        """Deterministically verify or explicitly refuse verification."""


def parse_python_ast(full_source: str | None) -> ast.Module | None:
    """Safely parse Python source text into an AST without executing or importing code."""
    if not full_source:
        return None
    try:
        return ast.parse(full_source)
    except SyntaxError:
        return None


def find_enclosing_function(
    tree: ast.Module, target_line: int
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """Return the innermost enclosing function covering target_line, if any."""
    candidates: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_lineno = node.end_lineno or node.lineno
            if node.lineno <= target_line <= end_lineno:
                candidates.append(node)
    if not candidates:
        return None
    return max(candidates, key=lambda fn: fn.lineno)


def get_function_param_names(func: ast.FunctionDef | ast.AsyncFunctionDef | None) -> set[str]:
    """Collect all parameter names of a function."""
    if func is None:
        return set()
    names = {arg.arg for arg in func.args.posonlyargs + func.args.args + func.args.kwonlyargs}
    if func.args.vararg:
        names.add(func.args.vararg.arg)
    if func.args.kwarg:
        names.add(func.args.kwarg.arg)
    return names


def find_calls_on_lines(tree: ast.AST, start_line: int, end_line: int) -> list[ast.Call]:
    """Return all ast.Call nodes whose span intersects [start_line, end_line]."""
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            node_end = node.end_lineno or node.lineno
            if node.lineno <= end_line and node_end >= start_line:
                calls.append(node)
    calls.sort(key=lambda c: (c.lineno, c.col_offset))
    return calls


def get_call_name(call: ast.Call) -> str:
    """Return dotted name for Call targets, preserving trailing attr for expressions."""
    parts: list[str] = []
    cur: ast.expr = call.func
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        return ".".join(reversed(parts))
    if parts:
        return ".".join(["<expr>", *reversed(parts)])
    return "<dynamic>"


def collect_local_assignments(
    scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.Module,
    before_line: int,
) -> dict[str, list[ast.expr]]:
    """Collect simple variable assignments occurring before or on before_line in a scope."""
    bindings: dict[str, list[ast.expr]] = {}
    body = scope.body
    for stmt in _iter_statements_in_order(body):
        if getattr(stmt, "lineno", 0) > before_line:
            continue
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    bindings.setdefault(target.id, []).append(stmt.value)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            if stmt.value is not None:
                bindings.setdefault(stmt.target.id, []).append(stmt.value)
        elif isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
            bindings.setdefault(stmt.target.id, []).append(
                ast.BinOp(
                    left=ast.Name(id=stmt.target.id, ctx=ast.Load()), op=stmt.op, right=stmt.value
                )
            )
    return bindings


def _iter_statements_in_order(stmts: list[ast.stmt]) -> list[ast.stmt]:
    ordered: list[ast.stmt] = []
    for stmt in stmts:
        ordered.append(stmt)
        for child_list_attr in ("body", "orelse", "finalbody"):
            child_list = getattr(stmt, child_list_attr, None)
            if isinstance(child_list, list):
                ordered.extend(_iter_statements_in_order(child_list))
        handlers = getattr(stmt, "handlers", None)
        if isinstance(handlers, list):
            for handler in handlers:
                if isinstance(handler, ast.ExceptHandler):
                    ordered.extend(_iter_statements_in_order(handler.body))
    return ordered


def classify_expr(
    expr: ast.expr,
    bindings: dict[str, list[ast.expr]],
    param_names: set[str],
    depth: int = 0,
    seen_vars: frozenset[str] = frozenset(),
) -> ExprKind:
    """Statically classify an AST expression as constant, dynamic_local, or ambiguous."""
    if depth > 8:
        return ExprKind.AMBIGUOUS_INDIRECTION

    if isinstance(expr, ast.Constant):
        return ExprKind.CONSTANT

    if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
        kinds = [
            classify_expr(elt, bindings, param_names, depth + 1, seen_vars) for elt in expr.elts
        ]
        if all(k == ExprKind.CONSTANT for k in kinds):
            return ExprKind.CONSTANT
        if any(k == ExprKind.DYNAMIC_LOCAL for k in kinds):
            return ExprKind.DYNAMIC_LOCAL
        if any(k == ExprKind.AMBIGUOUS_INDIRECTION for k in kinds):
            return ExprKind.AMBIGUOUS_INDIRECTION
        return ExprKind.CONSTANT

    if isinstance(expr, ast.JoinedStr):
        has_dynamic = False
        for val in expr.values:
            if isinstance(val, ast.FormattedValue):
                inner = classify_expr(val.value, bindings, param_names, depth + 1, seen_vars)
                if inner == ExprKind.AMBIGUOUS_INDIRECTION:
                    return ExprKind.AMBIGUOUS_INDIRECTION
                if inner == ExprKind.DYNAMIC_LOCAL:
                    has_dynamic = True
                elif inner == ExprKind.CONSTANT:
                    # f"{'x'}" is still constant, though rare; dynamic vars become DYNAMIC_LOCAL
                    pass
        return ExprKind.DYNAMIC_LOCAL if has_dynamic else ExprKind.CONSTANT

    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Mod)):
        left_k = classify_expr(expr.left, bindings, param_names, depth + 1, seen_vars)
        right_k = classify_expr(expr.right, bindings, param_names, depth + 1, seen_vars)
        if ExprKind.AMBIGUOUS_INDIRECTION in (left_k, right_k):
            return ExprKind.AMBIGUOUS_INDIRECTION
        if ExprKind.DYNAMIC_LOCAL in (left_k, right_k):
            return ExprKind.DYNAMIC_LOCAL
        return ExprKind.CONSTANT

    if isinstance(expr, ast.Call):
        # String .format(...)
        if isinstance(expr.func, ast.Attribute) and expr.func.attr == "format":
            base_k = classify_expr(expr.func.value, bindings, param_names, depth + 1, seen_vars)
            arg_kinds = [
                classify_expr(a, bindings, param_names, depth + 1, seen_vars) for a in expr.args
            ] + [
                classify_expr(kw.value, bindings, param_names, depth + 1, seen_vars)
                for kw in expr.keywords
            ]
            if base_k == ExprKind.AMBIGUOUS_INDIRECTION or any(
                k == ExprKind.AMBIGUOUS_INDIRECTION for k in arg_kinds
            ):
                return ExprKind.AMBIGUOUS_INDIRECTION
            if base_k == ExprKind.DYNAMIC_LOCAL or any(
                k == ExprKind.DYNAMIC_LOCAL for k in arg_kinds
            ):
                return ExprKind.DYNAMIC_LOCAL
            return ExprKind.CONSTANT
        return ExprKind.AMBIGUOUS_INDIRECTION

    if isinstance(expr, ast.Name):
        if expr.id in seen_vars:
            return ExprKind.AMBIGUOUS_INDIRECTION
        assigned = bindings.get(expr.id)
        if assigned:
            latest = assigned[-1]
            return classify_expr(latest, bindings, param_names, depth + 1, seen_vars | {expr.id})
        if expr.id in param_names:
            return ExprKind.DYNAMIC_LOCAL
        return ExprKind.AMBIGUOUS_INDIRECTION

    if isinstance(expr, ast.Attribute):
        # e.g. request.args or obj.attr -> external/request-derived if root is a param
        root = expr.value
        while isinstance(root, ast.Attribute):
            root = root.value
        if isinstance(root, ast.Name) and root.id in param_names:
            return ExprKind.DYNAMIC_LOCAL
        return ExprKind.AMBIGUOUS_INDIRECTION

    if isinstance(expr, ast.Subscript):
        root_k = classify_expr(expr.value, bindings, param_names, depth + 1, seen_vars)
        if root_k == ExprKind.DYNAMIC_LOCAL:
            return ExprKind.DYNAMIC_LOCAL
        return ExprKind.AMBIGUOUS_INDIRECTION

    return ExprKind.AMBIGUOUS_INDIRECTION


def get_keyword_arg(call: ast.Call, name: str) -> ast.expr | None:
    """Return value expression for keyword argument `name`, or None if absent."""
    for kw in call.keywords:
        if kw.arg == name:
            return kw.value
    return None


def has_kwargs_unpacking(call: ast.Call) -> bool:
    """Return True if call contains **kwargs or *args unpacking."""
    return any(kw.arg is None for kw in call.keywords) or any(
        isinstance(arg, ast.Starred) for arg in call.args
    )
