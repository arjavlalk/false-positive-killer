"""API request and response Pydantic v2 schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from fpk_core.models import (
    BenchmarkReport,
    HumanDecision,
    NormalizedFinding,
    ReproducibilityMetadata,
    SourceContext,
    TriageStatus,
    TriageSummaryCounts,
    VerificationOutcome,
)


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["ok"]
    version: str
    ai_mode: str
    verifiers_loaded: int


class WorkspaceOption(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    label: str
    description: str


class DemoOption(BaseModel):
    model_config = ConfigDict(extra="forbid")
    demo_id: str
    label: str
    tool: str
    description: str


class WorkspacesCatalogResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workspaces: list[WorkspaceOption]
    demos: list[DemoOption]


class DemoRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    demo_id: Literal["semgrep_demo", "codeql_demo"] = "semgrep_demo"


class HumanDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "override"]
    decided_status: TriageStatus | None = None
    reviewer: str = Field(min_length=1, max_length=120)
    note: str = Field(default="", max_length=4000)


class PersistedFindingDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    run_id: str
    finding: NormalizedFinding
    context: SourceContext
    outcome: VerificationOutcome
    human_decision: HumanDecision
    ai_summary: str | None = None
    safety_disclaimer: str
    created_at: datetime


class TriageRunSummaryDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    sarif_filename: str
    workspace_label: str
    tool_name: str
    tool_version: str
    sarif_sha256: str
    summary: TriageSummaryCounts
    created_at: datetime


class TriageRunDetailDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    sarif_filename: str
    workspace_label: str
    reproducibility: ReproducibilityMetadata
    summary: TriageSummaryCounts
    findings: list[PersistedFindingDTO]
    false_positive_disclaimer: str
    created_at: datetime


class VerifierMetadataDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verifier_id: str
    version: str
    description: str
    supported_rules: list[str]
    cwe_ids: list[str]


class VerifiersAndBenchmarkResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verifiers: list[VerifierMetadataDTO]
    benchmark: BenchmarkReport


class OverviewStatsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total_runs: int
    imported_findings: int
    confirmed: int
    likely_false_positive: int
    needs_review: int
    not_reproducible: int
    human_approved: int
    human_overridden: int
    recent_runs: list[TriageRunSummaryDTO]
    benchmark_summary: BenchmarkReport
