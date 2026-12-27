import type {
  OverviewStats,
  PersistedFinding,
  TriageRunDetail,
  TriageRunSummary,
  TriageStatus,
  VerifiersAndBenchmarkResponse,
  WorkspacesCatalog,
} from "./types";

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  if (process.env.NODE_ENV !== "production") {
    return "http://127.0.0.1:8000";
  }
  throw new Error(
    "NEXT_PUBLIC_API_URL is missing in production environment configuration."
  );
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const payload = (await res.json()) as { detail?: string };
      if (payload?.detail) {
        detail = payload.detail;
      }
    } catch {
      // keep fallback detail
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function fetchOverview(): Promise<OverviewStats> {
  return apiFetch<OverviewStats>("/api/v1/overview");
}

export function fetchWorkspaces(): Promise<WorkspacesCatalog> {
  return apiFetch<WorkspacesCatalog>("/api/v1/workspaces");
}

export function fetchRuns(): Promise<TriageRunSummary[]> {
  return apiFetch<TriageRunSummary[]>("/api/v1/runs");
}

export function fetchRunDetail(runId: string): Promise<TriageRunDetail> {
  return apiFetch<TriageRunDetail>(`/api/v1/runs/${encodeURIComponent(runId)}`);
}

export function runCuratedDemo(
  demoId: "semgrep_demo" | "codeql_demo"
): Promise<TriageRunDetail> {
  return apiFetch<TriageRunDetail>("/api/v1/runs/demo", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ demo_id: demoId }),
  });
}

export async function uploadSarifRun(
  file: File,
  workspaceKey: string
): Promise<TriageRunDetail> {
  const baseUrl = getApiBaseUrl();
  const form = new FormData();
  form.append("sarif_file", file);
  form.append("workspace_key", workspaceKey);

  const res = await fetch(`${baseUrl}/api/v1/runs/import`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    let detail = `Import failed (${res.status})`;
    try {
      const payload = (await res.json()) as { detail?: string };
      if (payload?.detail) {
        detail = payload.detail;
      }
    } catch {
      // keep fallback
    }
    throw new Error(detail);
  }
  return (await res.json()) as TriageRunDetail;
}

export function submitHumanDecision(
  findingPk: string,
  payload: {
    action: "approve" | "override";
    decided_status?: TriageStatus;
    reviewer: string;
    note: string;
  }
): Promise<PersistedFinding> {
  return apiFetch<PersistedFinding>(
    `/api/v1/findings/${encodeURIComponent(findingPk)}/decision`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}

export function fetchBenchmarksAndVerifiers(): Promise<VerifiersAndBenchmarkResponse> {
  return apiFetch<VerifiersAndBenchmarkResponse>("/api/v1/benchmarks");
}

export function getReportDownloadUrl(runId: string, format: "json" | "html"): string {
  return `${getApiBaseUrl()}/api/v1/runs/${encodeURIComponent(runId)}/report.${format}`;
}
