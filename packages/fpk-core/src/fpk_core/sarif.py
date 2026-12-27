"""Safe SARIF 2.1.0 parser and finding normalizer."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from fpk_core.models import NormalizedFinding, Severity
from fpk_core.security import (
    MAX_JSON_DEPTH,
    MAX_SARIF_BYTES,
    SecurityValidationError,
    check_json_depth_and_parse,
    normalize_relative_uri,
    redact_secrets,
    sha256_bytes,
)

_CWE_RE = re.compile(r"cwe[-_]?(\d+)", re.IGNORECASE)


class SarifValidationError(SecurityValidationError):
    """Raised when SARIF 2.1.0 payload structure is invalid or unsupported."""


class _SarifArtifactLocation(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    uri: str = Field(min_length=1, max_length=1024)
    uri_base_id: str | None = Field(default=None, alias="uriBaseId")


class _SarifRegion(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    start_line: int = Field(default=1, ge=1, alias="startLine")
    end_line: int | None = Field(default=None, ge=1, alias="endLine")
    start_column: int | None = Field(default=None, ge=1, alias="startColumn")
    end_column: int | None = Field(default=None, ge=1, alias="endColumn")


class _SarifPhysicalLocation(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    artifact_location: _SarifArtifactLocation = Field(alias="artifactLocation")
    region: _SarifRegion = Field(default_factory=_SarifRegion)


class _SarifLocation(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    physical_location: _SarifPhysicalLocation | None = Field(default=None, alias="physicalLocation")


class _SarifMessage(BaseModel):
    model_config = ConfigDict(extra="allow")
    text: str | None = Field(default=None, max_length=16000)
    markdown: str | None = Field(default=None, max_length=16000)


class _SarifRule(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    id: str = Field(min_length=1, max_length=256)
    name: str | None = Field(default=None, max_length=256)
    short_description: _SarifMessage | None = Field(default=None, alias="shortDescription")
    properties: dict[str, Any] = Field(default_factory=dict)


class _SarifDriver(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    name: str = Field(min_length=1, max_length=128)
    version: str | None = Field(default=None, max_length=128)
    semantic_version: str | None = Field(default=None, alias="semanticVersion", max_length=128)
    rules: list[_SarifRule] = Field(default_factory=list)


class _SarifTool(BaseModel):
    model_config = ConfigDict(extra="allow")
    driver: _SarifDriver
    extensions: list[_SarifDriver] = Field(default_factory=list)


class _SarifResult(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    rule_id: str | None = Field(default=None, alias="ruleId", max_length=256)
    rule_index: int | None = Field(default=None, alias="ruleIndex", ge=0)
    level: str = Field(default="warning", max_length=32)
    message: _SarifMessage = Field(default_factory=_SarifMessage)
    locations: list[_SarifLocation] = Field(default_factory=list)
    fingerprints: dict[str, str] = Field(default_factory=dict)
    partial_fingerprints: dict[str, str] = Field(default_factory=dict, alias="partialFingerprints")
    properties: dict[str, Any] = Field(default_factory=dict)


class _SarifRun(BaseModel):
    model_config = ConfigDict(extra="allow")
    tool: _SarifTool
    results: list[_SarifResult] = Field(default_factory=list)


class _SarifDocument(BaseModel):
    model_config = ConfigDict(extra="allow")
    version: str = Field(min_length=1, max_length=32)
    runs: list[_SarifRun] = Field(min_length=1)


def _normalize_tool_name(raw_name: str) -> str:
    lowered = raw_name.strip().lower()
    if "semgrep" in lowered:
        return "semgrep"
    if "codeql" in lowered:
        return "codeql"
    if "bandit" in lowered:
        return "bandit"
    slug = re.sub(r"[^a-z0-9._-]+", "-", lowered).strip("-")
    return slug or "unknown-scanner"


def _extract_cwes(rule: _SarifRule | None, result: _SarifResult) -> list[str]:
    found: list[str] = []
    sources: list[Any] = []
    if rule is not None:
        sources.extend([rule.properties.get("tags"), rule.properties.get("cwe")])
    sources.extend([result.properties.get("tags"), result.properties.get("cwe")])

    for src in sources:
        if isinstance(src, str):
            for m in _CWE_RE.finditer(src):
                cwe = f"CWE-{int(m.group(1))}"
                if cwe not in found:
                    found.append(cwe)
        elif isinstance(src, list):
            for item in src:
                if isinstance(item, str):
                    for m in _CWE_RE.finditer(item):
                        cwe = f"CWE-{int(m.group(1))}"
                        if cwe not in found:
                            found.append(cwe)
    return found


def _map_severity(level: str, rule: _SarifRule | None, result: _SarifResult) -> Severity:
    for props in (result.properties, rule.properties if rule else {}):
        raw_score = props.get("security-severity")
        if raw_score is not None:
            try:
                score = float(raw_score)
                if score >= 9.0:
                    return Severity.CRITICAL
                if score >= 7.0:
                    return Severity.HIGH
                if score >= 4.0:
                    return Severity.MEDIUM
                if score > 0.0:
                    return Severity.LOW
            except (TypeError, ValueError):
                pass

    norm = level.strip().lower()
    if norm == "error":
        return Severity.HIGH
    if norm == "warning":
        return Severity.MEDIUM
    if norm == "note":
        return Severity.LOW
    if norm == "none":
        return Severity.INFO
    return Severity.MEDIUM


def _clean_sarif_uri(raw_uri: str) -> str:
    stripped = raw_uri.strip()
    if stripped.startswith("%SRCROOT%/"):
        stripped = stripped[len("%SRCROOT%/") :]
    elif stripped.startswith("%SRCROOT%\\"):
        stripped = stripped[len("%SRCROOT%\\") :]
    return normalize_relative_uri(stripped)


def _resolve_rule(run: _SarifRun, result: _SarifResult) -> tuple[str, _SarifRule | None]:
    rules = list(run.tool.driver.rules)
    for ext in run.tool.extensions:
        rules.extend(ext.rules)

    by_id = {r.id: r for r in rules}
    if result.rule_id and result.rule_id in by_id:
        return result.rule_id, by_id[result.rule_id]
    if result.rule_index is not None and 0 <= result.rule_index < len(rules):
        rule = rules[result.rule_index]
        return result.rule_id or rule.id, rule
    if result.rule_id:
        return result.rule_id, None
    raise SarifValidationError("SARIF result is missing both ruleId and valid ruleIndex")


def parse_sarif(
    raw_payload: bytes | str,
    max_bytes: int = MAX_SARIF_BYTES,
    max_depth: int = MAX_JSON_DEPTH,
) -> tuple[list[NormalizedFinding], str, str, str]:
    """Parse SARIF 2.1.0 JSON safely and return (findings, sarif_sha256, tool_name, tool_version).

    Rejects oversized payloads, deep JSON nesting, invalid SARIF schemas, and unsafe URIs.
    """
    raw_bytes = raw_payload.encode("utf-8") if isinstance(raw_payload, str) else raw_payload
    sarif_sha256 = sha256_bytes(raw_bytes)
    parsed = check_json_depth_and_parse(raw_bytes, max_bytes=max_bytes, max_depth=max_depth)

    if not isinstance(parsed, dict):
        raise SarifValidationError("SARIF root must be a JSON object")

    try:
        doc = _SarifDocument.model_validate(parsed)
    except ValidationError as exc:
        raise SarifValidationError(
            f"Invalid SARIF 2.1.0 document: {exc.errors()[0]['msg']}"
        ) from exc

    if not doc.version.startswith("2.1"):
        raise SarifValidationError(f"Unsupported SARIF version {doc.version!r}; expected 2.1.0")

    findings: list[NormalizedFinding] = []
    primary_tool = _normalize_tool_name(doc.runs[0].tool.driver.name)
    primary_version = (
        doc.runs[0].tool.driver.semantic_version or doc.runs[0].tool.driver.version or "unknown"
    )

    for run_idx, run in enumerate(doc.runs):
        tool_name = _normalize_tool_name(run.tool.driver.name)
        tool_version = run.tool.driver.semantic_version or run.tool.driver.version or "unknown"

        for res_idx, res in enumerate(run.results):
            rule_id, rule = _resolve_rule(run, res)
            if not res.locations or res.locations[0].physical_location is None:
                raise SarifValidationError(
                    f"SARIF run[{run_idx}].results[{res_idx}] is missing physicalLocation"
                )
            phys = res.locations[0].physical_location
            rel_uri = _clean_sarif_uri(phys.artifact_location.uri)

            start_line = phys.region.start_line
            end_line = phys.region.end_line if phys.region.end_line is not None else start_line
            if end_line < start_line:
                end_line = start_line

            raw_message = res.message.text or res.message.markdown or rule_id
            message = redact_secrets(raw_message.strip())[:8000]

            fp_candidate = (
                res.partial_fingerprints.get("primaryLocationLineHash")
                or res.fingerprints.get("matchBasedId/v1")
                or next(iter(res.partial_fingerprints.values()), None)
                or next(iter(res.fingerprints.values()), None)
            )
            if not fp_candidate:
                fp_candidate = sha256_bytes(
                    f"{tool_name}:{rule_id}:{rel_uri}:{start_line}:{message}".encode()
                )[:32]

            finding_id = sha256_bytes(
                f"{run_idx}:{res_idx}:{tool_name}:{rule_id}:{rel_uri}:{start_line}:{fp_candidate}".encode()
            )[:16]

            rule_name = ""
            if rule is not None:
                rule_name = (
                    rule.name
                    or (rule.short_description.text if rule.short_description else "")
                    or ""
                )

            findings.append(
                NormalizedFinding(
                    finding_id=finding_id,
                    tool=tool_name,
                    tool_version=tool_version,
                    rule_id=rule_id,
                    rule_name=rule_name[:256],
                    cwe_ids=_extract_cwes(rule, res),
                    severity=_map_severity(res.level, rule, res),
                    raw_level=res.level.strip().lower() or "warning",
                    uri=rel_uri,
                    start_line=start_line,
                    end_line=end_line,
                    start_column=phys.region.start_column,
                    end_column=phys.region.end_column,
                    message=message,
                    fingerprint=fp_candidate[:256],
                )
            )

    return findings, sarif_sha256, primary_tool, primary_version
