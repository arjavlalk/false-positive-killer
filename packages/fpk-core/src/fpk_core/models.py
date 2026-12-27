"""Core domain models for False Positive Killer (FPK)."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FPK_VERSION = "0.1.0"
FALSE_POSITIVE_DISCLAIMER = (
    "likely_false_positive is NOT proven safe. Production findings must never be "
    "auto-closed or suppressed without explicit human approval."
)
GENERAL_REVIEW_NOTICE = (
    "Deterministic checks verify bounded code patterns only; final closure requires human review."
)


class TriageStatus(StrEnum):
    """Deterministic or human-reviewed triage classification."""

    CONFIRMED = "confirmed"
    LIKELY_FALSE_POSITIVE = "likely_false_positive"
    NEEDS_REVIEW = "needs_review"
    NOT_REPRODUCIBLE = "not_reproducible"


class Severity(StrEnum):
    """Normalized finding severity."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class HumanDecisionState(StrEnum):
    """Lifecycle state of human-in-the-loop sign-off."""

    PENDING = "pending"
    APPROVED = "approved"
    OVERRIDDEN = "overridden"


class HumanDecision(BaseModel):
    """Explicit human reviewer decision for a finding."""

    model_config = ConfigDict(extra="forbid")

    state: HumanDecisionState = HumanDecisionState.PENDING
    decided_status: TriageStatus | None = None
    reviewer: str | None = Field(default=None, max_length=120)
    note: str = Field(default="", max_length=4000)
    decided_at: datetime | None = None

    @model_validator(mode="after")
    def validate_decision_consistency(self) -> HumanDecision:
        if self.state != HumanDecisionState.PENDING:
            if self.decided_status is None:
                raise ValueError("decided_status is required when state is approved or overridden")
            if not self.reviewer or not self.reviewer.strip():
                raise ValueError("reviewer is required when state is approved or overridden")
            if self.decided_at is None:
                self.decided_at = datetime.now(UTC)
        return self


class NormalizedFinding(BaseModel):
    """Normalized static-analysis finding extracted from SARIF 2.1.0."""

    model_config = ConfigDict(extra="forbid")

    finding_id: str = Field(min_length=1, max_length=128)
    tool: str = Field(min_length=1, max_length=128)
    tool_version: str = Field(default="unknown", max_length=128)
    rule_id: str = Field(min_length=1, max_length=256)
    rule_name: str = Field(default="", max_length=256)
    cwe_ids: list[str] = Field(default_factory=list)
    severity: Severity
    raw_level: str = Field(default="warning", max_length=64)
    uri: str = Field(min_length=1, max_length=1024)
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    start_column: int | None = Field(default=None, ge=1)
    end_column: int | None = Field(default=None, ge=1)
    message: str = Field(max_length=8000)
    fingerprint: str = Field(min_length=1, max_length=256)


class SourceLine(BaseModel):
    """Single source line from a verified workspace file."""

    model_config = ConfigDict(extra="forbid")

    line_number: int = Field(ge=1)
    content: str
    is_target: bool = False


class SourceContext(BaseModel):
    """Read-only source context window around a finding."""

    model_config = ConfigDict(extra="forbid")

    uri: str
    resolved_path_rel: str
    file_sha256: str | None = None
    start_line: int = Field(ge=0)
    end_line: int = Field(ge=0)
    target_start_line: int = Field(ge=1)
    target_end_line: int = Field(ge=1)
    lines: list[SourceLine] = Field(default_factory=list)
    raw_excerpt: str = ""
    read_error: str | None = None


class EvidenceRecord(BaseModel):
    """Structured deterministic evidence gathered by a verifier."""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(min_length=1, max_length=64)
    verifier_id: str = Field(min_length=1, max_length=128)
    summary: str = Field(max_length=2000)
    line: int | None = Field(default=None, ge=1)
    symbol: str | None = Field(default=None, max_length=256)
    details: dict[str, str | int | bool | list[str]] = Field(default_factory=dict)


class VerificationOutcome(BaseModel):
    """Outcome produced strictly by deterministic verification or explicit refusal."""

    model_config = ConfigDict(extra="forbid")

    verifier_id: str = Field(min_length=1, max_length=128)
    verifier_version: str = Field(default=FPK_VERSION, max_length=32)
    status: TriageStatus
    confidence: Literal["deterministic", "refused", "unverified"]
    rationale: str = Field(max_length=4000)
    evidence: list[EvidenceRecord] = Field(default_factory=list)
    refusal_reason: str | None = Field(default=None, max_length=1000)
    safety_notice: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def populate_safety_notice(self) -> VerificationOutcome:
        if self.status == TriageStatus.LIKELY_FALSE_POSITIVE and not self.safety_notice:
            self.safety_notice = FALSE_POSITIVE_DISCLAIMER
        return self


class ReproducibilityMetadata(BaseModel):
    """Cryptographic and command-line metadata to reproduce a triage run."""

    model_config = ConfigDict(extra="forbid")

    fpk_version: str = FPK_VERSION
    tool_name: str
    tool_version: str = "unknown"
    command: str
    sarif_sha256: str
    source_hashes: dict[str, str] = Field(default_factory=dict)
    verifier_versions: dict[str, str] = Field(default_factory=dict)
    ai_mode: str = "disabled"
    executed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TriageResult(BaseModel):
    """Complete finding record combining scanner, deterministic verifier, and human review."""

    model_config = ConfigDict(extra="forbid")

    finding: NormalizedFinding
    context: SourceContext
    outcome: VerificationOutcome
    human_decision: HumanDecision = Field(default_factory=HumanDecision)
    ai_summary: str | None = None
    safety_disclaimer: str = GENERAL_REVIEW_NOTICE

    @model_validator(mode="after")
    def enforce_disclaimer(self) -> TriageResult:
        if self.outcome.status == TriageStatus.LIKELY_FALSE_POSITIVE:
            self.safety_disclaimer = FALSE_POSITIVE_DISCLAIMER
        elif not self.safety_disclaimer:
            self.safety_disclaimer = GENERAL_REVIEW_NOTICE
        return self

    @property
    def effective_status(self) -> TriageStatus:
        """Return human-overridden/approved status when decided, else automated status."""
        if (
            self.human_decision.state != HumanDecisionState.PENDING
            and self.human_decision.decided_status is not None
        ):
            return self.human_decision.decided_status
        return self.outcome.status


class TriageSummaryCounts(BaseModel):
    """Aggregated counts for a triage report."""

    model_config = ConfigDict(extra="forbid")

    total: int = 0
    confirmed: int = 0
    likely_false_positive: int = 0
    needs_review: int = 0
    not_reproducible: int = 0
    human_approved: int = 0
    human_overridden: int = 0
    human_pending: int = 0


class TriageReport(BaseModel):
    """Auditable, reproducible triage report."""

    model_config = ConfigDict(extra="forbid")

    report_id: str
    sarif_filename: str
    workspace_label: str
    reproducibility: ReproducibilityMetadata
    summary: TriageSummaryCounts
    results: list[TriageResult]
    false_positive_disclaimer: str = FALSE_POSITIVE_DISCLAIMER


class BenchmarkExpectation(StrEnum):
    """Ground-truth label for a benchmark fixture case."""

    VULNERABLE = "confirmed"
    SAFE_PATCH = "likely_false_positive"
    AMBIGUOUS_REFUSAL = "needs_review"


class BenchmarkCase(BaseModel):
    """Single case inside a curated benchmark manifest."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    title: str
    category: str
    tool: str
    sarif_file: str
    rule_id: str
    file_uri: str
    line: int = Field(ge=1)
    expected_status: BenchmarkExpectation
    description: str


class BenchmarkCaseResult(BaseModel):
    """Observed outcome for one benchmark case."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    title: str
    category: str
    tool: str
    rule_id: str
    file_uri: str
    line: int
    expected_status: TriageStatus
    actual_status: TriageStatus
    verifier_id: str
    passed: bool
    classification: Literal[
        "TP", "TN", "FP", "FN", "REFUSAL_EXPECTED", "REFUSAL_UNEXPECTED", "MISMATCH"
    ]
    rationale: str


class BenchmarkMetrics(BaseModel):
    """Real computed metrics over paired benchmark fixtures."""

    model_config = ConfigDict(extra="forbid")

    total_cases: int
    passed_cases: int
    true_positives: int
    true_negatives: int
    false_positives: int
    false_negatives: int
    expected_refusals_caught: int
    unexpected_refusals: int
    precision: float | None
    recall: float | None
    refusal_rate: float


class BenchmarkReport(BaseModel):
    """Full benchmark execution report."""

    model_config = ConfigDict(extra="forbid")

    executed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    fpk_version: str = FPK_VERSION
    manifest_sha256: str
    metrics: BenchmarkMetrics
    cases: list[BenchmarkCaseResult]
