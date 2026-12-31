"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  Download,
  FileText,
  Play,
  Search,
  ShieldAlert,
} from "lucide-react";
import {
  fetchRunDetail,
  fetchRuns,
  getReportDownloadUrl,
  runCuratedDemo,
  submitHumanDecision,
} from "@/lib/api";
import type {
  PersistedFinding,
  TriageRunDetail,
  TriageRunSummary,
  TriageStatus,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { CodeViewer } from "@/components/code-viewer";
import { useAuthUser } from "@/components/auth-provider";
import { FourColumnCard } from "@/components/four-column-card";
import {
  Button,
  Card,
  ErrorBanner,
  GlassPill,
  Skeleton,
  StatusBadge,
} from "@/components/ui-primitives";

const STATUS_FILTERS: { value: string; label: string }[] = [
  { value: "all", label: "All" },
  { value: "confirmed", label: "Real Bugs" },
  { value: "likely_false_positive", label: "Likely FP" },
  { value: "needs_review", label: "Needs Human" },
];

export function TriageStudioClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const requestedRunId = searchParams.get("runId");

  const [runs, setRuns] = useState<TriageRunSummary[]>([]);
  const [activeRun, setActiveRun] = useState<TriageRunDetail | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const authUser = useAuthUser();
  const [reviewerName, setReviewerName] = useState(
    authUser?.email ?? "appsec.reviewer"
  );
  const [reviewNote, setReviewNote] = useState("");
  const [overrideStatus, setOverrideStatus] = useState<TriageStatus>("confirmed");
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [decisionSuccess, setDecisionSuccess] = useState<string | null>(null);

  const loadRunsAndDetail = useCallback(async (targetRunId: string | null) => {
    setLoading(true);
    setError(null);
    try {
      const allRuns = await fetchRuns();
      setRuns(allRuns);
      const chosenId = targetRunId || (allRuns.length > 0 ? allRuns[0].id : null);
      if (!chosenId) {
        setActiveRun(null);
        setSelectedId(null);
        return;
      }
      const detail = await fetchRunDetail(chosenId);
      setActiveRun(detail);
      if (detail.findings.length > 0) {
        setSelectedId((prev) =>
          prev && detail.findings.some((f) => f.id === prev) ? prev : detail.findings[0].id
        );
      } else {
        setSelectedId(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRunsAndDetail(requestedRunId);
  }, [requestedRunId, loadRunsAndDetail]);

  const findings = useMemo(() => activeRun?.findings ?? [], [activeRun]);

  const filteredFindings = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return findings.filter((item) => {
      if (statusFilter !== "all" && item.outcome.status !== statusFilter) return false;
      if (q) {
        const hay = `${item.finding.rule_id} ${item.finding.uri} ${item.finding.message}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [findings, searchQuery, statusFilter]);

  const selectedFinding: PersistedFinding | null = useMemo(() => {
    if (filteredFindings.length === 0) return null;
    return filteredFindings.find((f) => f.id === selectedId) ?? filteredFindings[0];
  }, [filteredFindings, selectedId]);

  useEffect(() => {
    if (selectedFinding) {
      setOverrideStatus(selectedFinding.outcome.status);
      setReviewNote(selectedFinding.human_decision.note || "");
      if (selectedFinding.human_decision.reviewer) {
        setReviewerName(selectedFinding.human_decision.reviewer);
      }
    }
  }, [selectedFinding]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      if (filteredFindings.length === 0) return;

      const idx = filteredFindings.findIndex((f) => f.id === selectedFinding?.id);
      if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedId(filteredFindings[Math.min(filteredFindings.length - 1, idx + 1)].id);
      } else if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedId(filteredFindings[Math.max(0, idx - 1)].id);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [filteredFindings, selectedFinding]);

  const handleDecision = async (action: "approve" | "override") => {
    if (!selectedFinding || !activeRun) return;
    if (!reviewerName.trim()) {
      setError("Enter your name before saving.");
      return;
    }
    setSubmittingDecision(true);
    setError(null);
    setDecisionSuccess(null);
    try {
      await submitHumanDecision(selectedFinding.id, {
        action,
        decided_status: action === "approve" ? selectedFinding.outcome.status : overrideStatus,
        reviewer: reviewerName.trim(),
        note: reviewNote.trim(),
      });
      const updatedRun = await fetchRunDetail(activeRun.id);
      setActiveRun(updatedRun);
      setDecisionSuccess(
        action === "approve"
          ? "Human sign-off recorded."
          : `Overridden to ${overrideStatus}.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save decision.");
    } finally {
      setSubmittingDecision(false);
    }
  };

  const handleQuickDemo = async () => {
    setLoading(true);
    setError(null);
    try {
      const run = await runCuratedDemo("semgrep_demo");
      router.replace(`/studio?runId=${encodeURIComponent(run.id)}`);
      await loadRunsAndDetail(run.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run sample.");
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-full" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <Skeleton className="h-[520px] lg:col-span-4" />
          <Skeleton className="h-[520px] lg:col-span-8" />
        </div>
      </div>
    );
  }

  if (!activeRun) {
    return (
      <Card className="p-8 text-center space-y-4 max-w-lg mx-auto">
        <ShieldAlert className="h-8 w-8 mx-auto text-[#354B60] dark:text-[#7394AC]" />
        <h1 className="text-lg font-semibold">No Scan Loaded</h1>
        <div className="flex justify-center gap-3">
          <Button onClick={() => void handleQuickDemo()} data-testid="studio-empty-demo-btn">
            <Play className="h-4 w-4" />
            <span>Run Sample Scan</span>
          </Button>
          <Link href="/import">
            <Button variant="secondary">Upload Scan</Button>
          </Link>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <Card className="p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            id="run-switcher"
            aria-label="Select Triage Run"
            value={activeRun.id}
            onChange={(e) => router.push(`/studio?runId=${encodeURIComponent(e.target.value)}`)}
            className="rounded-lg border border-[#B8D0DE] dark:border-[#B8D0DE]/30 bg-white dark:bg-[#101820] px-3 py-1.5 text-sm font-medium"
          >
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.sarif_filename} ({r.tool_name}) · {r.summary.total}
              </option>
            ))}
          </select>
          <GlassPill className="font-mono">
            Approved: {activeRun.summary.human_approved}/{activeRun.summary.total}
          </GlassPill>
        </div>

        <div className="flex items-center gap-2">
          <a
            href={getReportDownloadUrl(activeRun.id, "json")}
            target="_blank"
            rel="noopener noreferrer"
          >
            <Button variant="secondary" className="text-xs py-1.5">
              <Download className="h-3.5 w-3.5" />
              <span>JSON</span>
            </Button>
          </a>
          <a
            href={getReportDownloadUrl(activeRun.id, "html")}
            target="_blank"
            rel="noopener noreferrer"
          >
            <Button variant="secondary" className="text-xs py-1.5" data-testid="export-html-link">
              <FileText className="h-3.5 w-3.5" />
              <span>HTML Report</span>
            </Button>
          </a>
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}
      {decisionSuccess && (
        <div
          role="status"
          data-testid="decision-toast"
          className="flex items-center gap-2 rounded-xl border border-[#99F6E4] bg-[#F0FDFA] px-4 py-2.5 text-sm text-[#0F766E] dark:border-[#0D9488]/50 dark:bg-[#0D9488]/20 dark:text-[#99F6E4]"
        >
          <CheckCircle2 className="h-4 w-4" />
          <span>{decisionSuccess}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        <Card className="lg:col-span-4 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]">
              Alerts ({filteredFindings.length}/{findings.length})
            </h2>
            <span className="text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]">j / k</span>
          </div>

          <div className="relative">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-[#354B60] dark:text-[#B8D0DE]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search file or rule..."
              aria-label="Search findings"
              className="w-full rounded-lg border border-[#B8D0DE] dark:border-[#B8D0DE]/25 bg-[#F0F5F7] dark:bg-[#101820] pl-9 pr-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-[#7394AC]"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {STATUS_FILTERS.map((sf) => (
              <button
                key={sf.value}
                type="button"
                onClick={() => setStatusFilter(sf.value)}
                className={cn(
                  "rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
                  statusFilter === sf.value
                    ? "border-[#354B60] bg-[#354B60] text-[#F0F5F7] dark:border-[#7394AC] dark:bg-[#7394AC] dark:text-[#101820]"
                    : "border-[#B8D0DE] text-[#354B60] hover:bg-[#F0F5F7] dark:border-[#B8D0DE]/25 dark:text-[#B8D0DE] dark:hover:bg-[#223242]"
                )}
              >
                {sf.label}
              </button>
            ))}
          </div>

          <div className="space-y-2 max-h-[640px] overflow-y-auto pr-1">
            {filteredFindings.length === 0 ? (
              <div className="py-6 text-center text-xs text-[#354B60] dark:text-[#B8D0DE]">
                No matching alerts.
              </div>
            ) : (
              filteredFindings.map((item) => {
                const isSelected = selectedFinding?.id === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    data-testid={`finding-row-${item.finding.finding_id}`}
                    className={cn(
                      "w-full text-left rounded-xl border p-3 transition-colors space-y-1",
                      isSelected
                        ? "border-[#354B60] bg-[#F0F5F7] dark:border-[#7394AC] dark:bg-[#223242]"
                        : "border-[#B8D0DE]/70 dark:border-[#B8D0DE]/20 hover:bg-[#F0F5F7]/60 dark:hover:bg-[#223242]/50"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge status={item.outcome.status} />
                      <span className="font-mono text-[10px] uppercase text-[#354B60] dark:text-[#B8D0DE]">
                        {item.human_decision.state}
                      </span>
                    </div>
                    <div className="font-mono text-xs font-medium truncate">
                      {item.finding.uri}:{item.finding.start_line}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </Card>

        <div className="lg:col-span-8 space-y-4">
          {selectedFinding ? (
            <>
              <CodeViewer context={selectedFinding.context} />
              <FourColumnCard item={selectedFinding} />

              <Card className="p-4 space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]">
                  Your Sign-Off
                </h3>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <label
                      htmlFor="reviewer-input"
                      className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]"
                    >
                      Reviewer Identity
                    </label>
                    <input
                      id="reviewer-input"
                      type="text"
                      value={reviewerName}
                      onChange={(e) => setReviewerName(e.target.value)}
                      className="w-full rounded-lg border border-[#B8D0DE] dark:border-[#B8D0DE]/25 bg-white dark:bg-[#101820] px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div className="space-y-1">
                    <label
                      htmlFor="override-status-select"
                      className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]"
                    >
                      Override Status
                    </label>
                    <select
                      id="override-status-select"
                      value={overrideStatus}
                      onChange={(e) => setOverrideStatus(e.target.value as TriageStatus)}
                      className="w-full rounded-lg border border-[#B8D0DE] dark:border-[#B8D0DE]/25 bg-white dark:bg-[#101820] px-3 py-1.5 text-sm"
                    >
                      <option value="confirmed">confirmed</option>
                      <option value="likely_false_positive">likely_false_positive</option>
                      <option value="needs_review">needs_review</option>
                      <option value="not_reproducible">not_reproducible</option>
                    </select>
                  </div>
                </div>

                <div className="space-y-1">
                  <label
                    htmlFor="reviewer-note"
                    className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]"
                  >
                    Reviewer Audit Note
                  </label>
                  <textarea
                    id="reviewer-note"
                    rows={2}
                    value={reviewNote}
                    onChange={(e) => setReviewNote(e.target.value)}
                    placeholder="Optional note..."
                    className="w-full rounded-lg border border-[#B8D0DE] dark:border-[#B8D0DE]/25 bg-white dark:bg-[#101820] px-3 py-1.5 text-sm"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    disabled={submittingDecision}
                    onClick={() => void handleDecision("approve")}
                    data-testid="approve-decision-btn"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    <span>{submittingDecision ? "Saving..." : "Approve"}</span>
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={submittingDecision}
                    onClick={() => void handleDecision("override")}
                    data-testid="override-decision-btn"
                  >
                    <span>Override</span>
                  </Button>
                </div>
              </Card>
            </>
          ) : (
            <Card className="p-8 text-center text-sm text-[#354B60] dark:text-[#B8D0DE]">
              Select an alert on the left.
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
