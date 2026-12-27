"""Deterministic Unsafe YAML & Deserialization verifier (pure AST, zero code execution)."""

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
    RuleVerifier,
    find_calls_on_lines,
    get_call_name,
    get_keyword_arg,
    has_kwargs_unpacking,
)

_SAFE_YAML_LOADERS = {"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"}
_UNSAFE_YAML_LOADERS = {
    "Loader",
    "UnsafeLoader",
    "FullLoader",
    "CLoader",
    "CUnsafeLoader",
    "CFullLoader",
}


def _extract_attr_or_name(expr: ast.expr) -> str | None:
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        return expr.attr
    return None


class UnsafeYamlDeserializationVerifier(RuleVerifier):
    """Distinguishes unsafe yaml.load / pickle calls from yaml.safe_load / SafeLoader."""

    verifier_id = "unsafe_yaml_deserialization_ast"
    version = "0.1.0"
    description = (
        "Verifies YAML and deserialization sinks via AST inspection: detects yaml.load without "
        "SafeLoader, yaml.unsafe_load, and pickle.loads vs. yaml.safe_load / SafeLoader."
    )
    supported_rules = (
        "python.lang.security.deserialization.avoid-pyyaml-load",
        "python.lang.security.deserialization.avoid-pickle",
        "py/unsafe-deserialization",
        "B506",
        "B301",
    )
    cwe_ids = ("CWE-502",)

    def can_verify(self, finding: NormalizedFinding) -> bool:
        rid = finding.rule_id.lower()
        return (
            "yaml" in rid
            or "pyyaml" in rid
            or "deserialization" in rid
            or "pickle" in rid
            or "b506" in rid
            or "b301" in rid
            or "CWE-502" in finding.cwe_ids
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
                rationale="Source text unavailable for YAML/deserialization AST analysis.",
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
        target_calls = [
            c
            for c in calls
            if get_call_name(c).startswith(("yaml.", "pickle.", "cPickle.", "json."))
        ]
        if not target_calls:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale="No direct yaml/pickle/json deserialization call found on target line.",
                refusal_reason=(
                    "Indirect or wrapper deserialization call cannot be statically verified."
                ),
            )

        call = target_calls[0]
        call_name = get_call_name(call)

        if has_kwargs_unpacking(call):
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=f"`{call_name}` uses **kwargs unpacking; Loader cannot be resolved.",
                refusal_reason="Unpacked **kwargs prevents deterministic Loader verification.",
            )

        if call_name in {"yaml.safe_load", "yaml.safe_load_all", "json.loads", "json.load"}:
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.LIKELY_FALSE_POSITIVE,
                confidence="deterministic",
                rationale=f"`{call_name}` restricts deserialization to safe primitives only.",
                evidence=[
                    EvidenceRecord(
                        kind="sanitization",
                        verifier_id=self.verifier_id,
                        summary=f"Safe deserializer `{call_name}` used.",
                        line=call.lineno,
                        symbol=call_name,
                    )
                ],
            )

        if call_name in {"yaml.unsafe_load", "yaml.unsafe_load_all", "yaml.full_load"} or (
            call_name.startswith(("pickle.", "cPickle."))
            and call_name.split(".")[-1] in {"loads", "load"}
        ):
            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.CONFIRMED,
                confidence="deterministic",
                rationale=(f"`{call_name}` allows arbitrary Python object deserialization / RCE."),
                evidence=[
                    EvidenceRecord(
                        kind="ast_sink",
                        verifier_id=self.verifier_id,
                        summary=f"Unsafe deserialization API `{call_name}` called.",
                        line=call.lineno,
                        symbol=call_name,
                    )
                ],
            )

        if call_name in {"yaml.load", "yaml.load_all"}:
            loader_expr = get_keyword_arg(call, "Loader")
            if loader_expr is None and len(call.args) >= 2:
                loader_expr = call.args[1]

            if loader_expr is None:
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.CONFIRMED,
                    confidence="deterministic",
                    rationale=f"`{call_name}` invoked without explicit `SafeLoader`.",
                    evidence=[
                        EvidenceRecord(
                            kind="ast_sink",
                            verifier_id=self.verifier_id,
                            summary=f"`{call_name}` missing Loader=SafeLoader.",
                            line=call.lineno,
                            symbol=call_name,
                        )
                    ],
                )

            loader_name = _extract_attr_or_name(loader_expr)
            if loader_name in _SAFE_YAML_LOADERS:
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.LIKELY_FALSE_POSITIVE,
                    confidence="deterministic",
                    rationale=f"`{call_name}` explicitly specifies `Loader={loader_name}`.",
                    evidence=[
                        EvidenceRecord(
                            kind="sanitization",
                            verifier_id=self.verifier_id,
                            summary=f"Explicit safe loader `{loader_name}` specified.",
                            line=call.lineno,
                            symbol=call_name,
                            details={"loader": loader_name},
                        )
                    ],
                )
            if loader_name in _UNSAFE_YAML_LOADERS:
                return VerificationOutcome(
                    verifier_id=self.verifier_id,
                    verifier_version=self.version,
                    status=TriageStatus.CONFIRMED,
                    confidence="deterministic",
                    rationale=f"`{call_name}` uses unsafe loader `Loader={loader_name}`.",
                    evidence=[
                        EvidenceRecord(
                            kind="ast_sink",
                            verifier_id=self.verifier_id,
                            summary=f"Unsafe YAML loader `{loader_name}` used.",
                            line=call.lineno,
                            symbol=call_name,
                            details={"loader": loader_name},
                        )
                    ],
                )

            return VerificationOutcome(
                verifier_id=self.verifier_id,
                verifier_version=self.version,
                status=TriageStatus.NEEDS_REVIEW,
                confidence="refused",
                rationale=(f"`{call_name}` passes dynamic or variable Loader; refusing to guess."),
                refusal_reason="YAML Loader is not statically known to be SafeLoader.",
            )

        return VerificationOutcome(
            verifier_id=self.verifier_id,
            verifier_version=self.version,
            status=TriageStatus.NEEDS_REVIEW,
            confidence="refused",
            rationale=f"Unsupported deserialization call `{call_name}`; manual review required.",
            refusal_reason="Call does not match a known deterministic YAML/pickle pattern.",
        )
