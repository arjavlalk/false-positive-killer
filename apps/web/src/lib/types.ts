export type TriageStatus =
  | "confirmed"
  | "likely_false_positive"
  | "needs_review"
  | "not_reproducible";

export type Severity = "critical" | "high" | "medium" | "low" | "info";

export type HumanDecisionState = "pending" | "approved" | "overridden";

export interface HumanDecision {
  state: HumanDecisionState;
  decided_status: TriageStatus | null;
  reviewer: string | null;
  note: string;
  decided_at: string | null;
}

export interface NormalizedFinding {
  finding_id: string;
  tool: string;
  tool_version: string;
  rule_id: string;
  rule_name: string;
  cwe_ids: string[];
  severity: Severity;
  raw_level: string;
  uri: string;
  start_line: number;
  end_line: number;
  start_column: number | null;
  end_column: number | null;
  message: string;
  fingerprint: string;
}

export interface SourceLine {
  line_number: number;
  content: string;
  is_target: boolean;
}

export interface SourceContext {
  uri: string;
  resolved_path_rel: string;
  file_sha256: string | null;
  start_line: number;
  end_line: number;
  target_start_line: number;
  target_end_line: number;
  lines: SourceLine[];
  raw_excerpt: string;
  read_error: string | null;
}

export interface EvidenceRecord {
  kind: string;
  verifier_id: string;
  summary: string;
  line: number | null;
  symbol: string | null;
  details: Record<string, string | number | boolean | string[]>;
}

export interface VerificationOutcome {
  verifier_id: string;
  verifier_version: string;
  status: TriageStatus;
  confidence: "deterministic" | "refused" | "unverified";
  rationale: string;
  evidence: EvidenceRecord[];
  refusal_reason: string | null;
  safety_notice: string | null;
}

export interface ReproducibilityMetadata {
  fpk_version: string;
  tool_name: string;
  tool_version: string;
  command: string;
  sarif_sha256: string;
  source_hashes: Record<string, string>;
  verifier_versions: Record<string, string>;
  ai_mode: string;
  executed_at: string;
}

export interface TriageSummaryCounts {
  total: number;
  confirmed: number;
  likely_false_positive: number;
  needs_review: number;
  not_reproducible: number;
  human_approved: number;
  human_overridden: number;
  human_pending: number;
}

export interface PersistedFinding {
  id: string;
  run_id: string;
  finding: NormalizedFinding;
  context: SourceContext;
  outcome: VerificationOutcome;
  human_decision: HumanDecision;
  ai_summary: string | null;
  safety_disclaimer: string;
  created_at: string;
}

export interface TriageRunSummary {
  id: string;
  sarif_filename: string;
  workspace_label: string;
  tool_name: string;
  tool_version: string;
  sarif_sha256: string;
  summary: TriageSummaryCounts;
  created_at: string;
}

export interface TriageRunDetail {
  id: string;
  sarif_filename: string;
  workspace_label: string;
  reproducibility: ReproducibilityMetadata;
  summary: TriageSummaryCounts;
  findings: PersistedFinding[];
  false_positive_disclaimer: string;
  created_at: string;
}

export interface BenchmarkCaseResult {
  case_id: string;
  title: string;
  category: string;
  tool: string;
  rule_id: string;
  file_uri: string;
  line: number;
  expected_status: TriageStatus;
  actual_status: TriageStatus;
  verifier_id: string;
  passed: boolean;
  classification: string;
  rationale: string;
}

export interface BenchmarkMetrics {
  total_cases: number;
  passed_cases: number;
  true_positives: number;
  true_negatives: number;
  false_positives: number;
  false_negatives: number;
  expected_refusals_caught: number;
  unexpected_refusals: number;
  precision: number | null;
  recall: number | null;
  refusal_rate: number;
}

export interface BenchmarkReport {
  executed_at: string;
  fpk_version: string;
  manifest_sha256: string;
  metrics: BenchmarkMetrics;
  cases: BenchmarkCaseResult[];
}

export interface OverviewStats {
  total_runs: number;
  imported_findings: number;
  confirmed: number;
  likely_false_positive: number;
  needs_review: number;
  not_reproducible: number;
  human_approved: number;
  human_overridden: number;
  recent_runs: TriageRunSummary[];
  benchmark_summary: BenchmarkReport;
}

export interface WorkspaceOption {
  key: string;
  label: string;
  description: string;
}

export interface DemoOption {
  demo_id: "semgrep_demo" | "codeql_demo";
  label: string;
  tool: string;
  description: string;
}

export interface WorkspacesCatalog {
  workspaces: WorkspaceOption[];
  demos: DemoOption[];
}

export interface VerifierMetadata {
  verifier_id: string;
  version: string;
  description: string;
  supported_rules: string[];
  cwe_ids: string[];
}

export interface VerifiersAndBenchmarkResponse {
  verifiers: VerifierMetadata[];
  benchmark: BenchmarkReport;
}
