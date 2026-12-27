"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  Download,
  FileText,
  Keyboard,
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
import { cn, formatUtcTimestamp } from "@/lib/utils";
import { CodeViewer } from "@/components/code-viewer";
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
  { value: "confirmed", label: "Confirmed" },
  { value: "likely_false_positive", label: "Likely FP" },
  { value: "needs_review", label: "Needs Review" },
  { value: "not_reproducible", label: "Not Reproducible" },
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

  // Filters
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [toolFilter, setToolFilter] = useState("all");
  const [reviewFilter, setReviewFilter] = useState("all");

  // Human review form
  const [reviewerName, setReviewerName] = useState("appsec.reviewer");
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
      setError(err instanceof Error ? err.message : "Failed to load triage studio.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRunsAndDetail(requestedRunId);
  }, [requestedRunId, loadRunsAndDetail]);

  const findings = useMemo(() => activeRun?.findings ?? [], [activeRun]);

  const availableTools = useMemo(
    () => Array.from(new Set(findings.map((f) => f.finding.tool))),
    [findings]
  );

  const filteredFindings = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return findings.filter((item) => {
      if (statusFilter !== "all" && item.outcome.status !== statusFilter) return false;
      if (severityFilter !== "all" && item.finding.severity !== severityFilter) return false;
      if (toolFilter !== "all" && item.finding.tool !== toolFilter) return false;
      if (reviewFilter !== "all" && item.human_decision.state !== reviewFilter) return false;
      if (q) {
        const hay = `${item.finding.rule_id} ${item.finding.uri} ${item.finding.message} ${item.outcome.verifier_id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [findings, searchQuery, statusFilter, severityFilter, toolFilter, reviewFilter]);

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

  // Keyboard navigation (`j` / `k` or ArrowDown / ArrowUp)
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") {
        return;
      }
      if (filteredFindings.length === 0) return;

      const idx = filteredFindings.findIndex((f) => f.id === selectedFinding?.id);
      if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        const nextIdx = Math.min(filteredFindings.length - 1, idx + 1);
        setSelectedId(filteredFindings[nextIdx].id);
      } else if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        const prevIdx = Math.max(0, idx - 1);
        setSelectedId(filteredFindings[prevIdx].id);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [filteredFindings, selectedFinding]);

  const handleDecision = async (action: "approve" | "override") => {
    if (!selectedFinding || !activeRun) return;
    if (!reviewerName.trim()) {
      setError("Reviewer identity is required before recording sign-off.");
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
          ? "Human sign-off recorded and persisted."
          : `Status overridden to ${overrideStatus} and persisted.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save human decision.");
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
      setError(err instanceof Error ? err.message : "Failed to launch demo run.");
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-14 w-full" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <Skeleton className="h-[520px] lg:col-span-4" />
          <Skeleton className="h-[520px] lg:col-span-8" />
        </div>
      </div>
    );
  }

  if (!activeRun) {
    return (
      <Card className="p-10 text-center space-y-4 max-w-2xl mx-auto">
        <ShieldAlert className="h-10 w-10 mx-auto text-[#7394AC]" />
        <h1 className="text-xl font-semibold">No Active Triage Run</h1>
        <p className="text-sm text-[#354B60] dark:text-[#B8D0DE]/80">
          Import a SARIF 2.1.0 report or launch the built-in Semgrep paired benchmark demo to open
          the split-pane triage studio.
        </p>
        <div className="flex justify-center gap-3">
          <Button onClick={() => void handleQuickDemo()} data-testid="studio-empty-demo-btn">
            <Play className="h-4 w-4" />
            <span>Launch Semgrep Demo</span>
          </Button>
          <Link href="/import">
            <Button variant="secondary">Go to Import</Button>
          </Link>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      {/* Top Run & Reproducibility Bar */}
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label htmlFor="run-switcher" className="sr-only">
              Select Triage Run
            </label>
            <select
              id="run-switcher"
              value={activeRun.id}
              onChange={(e) => router.push(`/studio?runId=${encodeURIComponent(e.target.value)}`)}
              className="rounded-lg border border-[#354B60]/30 dark:border-[#B8D0DE]/25 bg-white dark:bg-[#101820] px-3 py-1.5 text-sm font-medium"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.sarif_filename} ({r.tool_name}) — {r.summary.total} findings
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 font-mono text-xs">
            <GlassPill>
              Tool: {activeRun.reproducibility.tool_name} {activeRun.reproducibility.tool_version}
            </GlassPill>
            <GlassPill>
              SARIF SHA: {activeRun.reproducibility.sarif_sha256.slice(0, 12)}
            </GlassPill>
            <GlassPill>
              Approved: {activeRun.summary.human_approved}/{activeRun.summary.total}
            </GlassPill>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={getReportDownloadUrl(activeRun.id, "json")}
            target="_blank"
            rel="noopener noreferrer"
          >
            <Button variant="secondary" className="text-xs py-1.5">
              <Download className="h-3.5 w-3.5" />
              <span>Export JSON</span>
            </Button>
          </a>
          <a
            href={getReportDownloadUrl(activeRun.id, "html")}
            target="_blank"
            rel="noopener noreferrer"
          >
            <Button variant="secondary" className="text-xs py-1.5" data-testid="export-html-link">
              <FileText className="h-3.5 w-3.5" />
              <span>Export HTML</span>
            </Button>
          </a>
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}
      {decisionSuccess && (
        <div
          role="status"
          data-testid="decision-toast"
          className="flex items-center gap-2 rounded-xl border border-[#0D9488]/50 bg-[#0D9488]/12 px-4 py-2.5 text-sm text-[#115E59] dark:text-[#5EEAD4]"
        >
          <CheckCircle2 className="h-4 w-4" />
          <span>{decisionSuccess}</span>
        </div>
      )}

      {/* Split-Pane Master-Detail Studio */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* Left Master Pane */}
        <Card className="lg:col-span-4 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]">
              Findings ({filteredFindings.length}/{findings.length})
            </h2>
            <span className="inline-flex items-center gap-1 text-[11px] font-mono text-[#354B60] dark:text-[#7394AC]">
              <Keyboard className="h-3.5 w-3.5" /> j / k
            </span>
          </div>

          <div className="relative">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-[#7394AC]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by rule, file, or message..."
              aria-label="Search findings"
              className="w-full rounded-lg border border-[#354B60]/25 dark:border-[#B8D0DE]/20 bg-[#F0F5F7]/70 dark:bg-[#101820] pl-9 pr-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-[#7394AC]"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {STATUS_FILTERS.map((sf) => (
              <button
                key={sf.value}
                type="button"
                onClick={() => setStatusFilter(sf.value)}
                className={cn(
                  "rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
                  statusFilter === sf.value
                    ? "border-[#7394AC] bg-[#7394AC]/25 text-[#101820] dark:text-[#F0F5F7]"
                    : "border-[#354B60]/20 dark:border-[#B8D0DE]/20 text-[#354B60] dark:text-[#B8D0DE]/80 hover:bg-[#354B60]/10"
                )}
              >
                {sf.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-3 gap-1.5">
            <select
              aria-label="Filter by severity"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="rounded-lg border border-[#354B60]/20 dark:border-[#B8D0DE]/20 bg-white dark:bg-[#101820] px-2 py-1 text-[11px]"
            >
              <option value="all">Severity: All</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <select
              aria-label="Filter by tool"
              value={toolFilter}
              onChange={(e) => setToolFilter(e.target.value)}
              className="rounded-lg border border-[#354B60]/20 dark:border-[#B8D0DE]/20 bg-white dark:bg-[#101820] px-2 py-1 text-[11px]"
            >
              <option value="all">Tool: All</option>
              {availableTools.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by human review state"
              value={reviewFilter}
              onChange={(e) => setReviewFilter(e.target.value)}
              className="rounded-lg border border-[#354B60]/20 dark:border-[#B8D0DE]/20 bg-white dark:bg-[#101820] px-2 py-1 text-[11px]"
            >
              <option value="all">Review: All</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="overridden">Overridden</option>
            </select>
          </div>

          <div className="space-y-2 max-h-[640px] overflow-y-auto pr-1">
            {filteredFindings.length === 0 ? (
              <div className="py-8 text-center text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                No findings match the current filters.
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
                      "w-full text-left rounded-xl border p-3 transition-all space-y-1.5",
                      isSelected
                        ? "border-[#7394AC] bg-[#7394AC]/15 shadow-sm"
                        : "border-[#354B60]/15 dark:border-[#B8D0DE]/15 hover:border-[#7394AC]/60"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge status={item.outcome.status} />
                      <span className="font-mono text-[10px] uppercase text-[#354B60] dark:text-[#B8D0DE]/75">
                        {item.human_decision.state}
                      </span>
                    </div>
                    <div className="font-mono text-xs font-medium truncate text-[#101820] dark:text-[#F0F5F7]">
                      {item.finding.uri}:{item.finding.start_line}
                    </div>
                    <div className="font-mono text-[11px] truncate text-[#354B60] dark:text-[#7394AC]">
                      {item.finding.rule_id}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </Card>

        {/* Right Detail Pane */}
        <div className="lg:col-span-8 space-y-4">
          {selectedFinding ? (
            <>
              {/* Reproducibility Strip */}
              <Card className="p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[#7394AC]">
                        {selectedFinding.finding.rule_id}
                      </span>
                      {selectedFinding.finding.cwe_ids.map((cwe) => (
                        <GlassPill key={cwe} className="font-mono text-[11px] py-0.5">
                          {cwe}
                        </GlassPill>
                      ))}
                    </div>
                    <div className="font-mono text-xs text-[#354B60] dark:text-[#B8D0DE]/85">
                      {selectedFinding.finding.uri}:{selectedFinding.finding.start_line}
                    </div>
                  </div>
                  <StatusBadge status={selectedFinding.outcome.status} />
                </div>

                <div className="flex flex-wrap gap-2 text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]/80 pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15">
                  <span>Cmd: {activeRun.reproducibility.command}</span>
                  <span>·</span>
                  <span>Executed: {formatUtcTimestamp(activeRun.reproducibility.executed_at)}</span>
                  <span>·</span>
                  <span>AI: {activeRun.reproducibility.ai_mode}</span>
                </div>
              </Card>

              {/* Code Viewer */}
              <CodeViewer context={selectedFinding.context} />

              {/* 4-Column Evidence Chain */}
              <FourColumnCard item={selectedFinding} />

              {/* Human Decision Controls */}
              <Card className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
                    Human-in-the-Loop Sign-Off
                  </h3>
                  <span className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                    Production suppression requires explicit reviewer sign-off
                  </span>
                </div>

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
                      placeholder="e.g. alice.sec"
                      className="w-full rounded-lg border border-[#354B60]/25 dark:border-[#B8D0DE]/20 bg-white dark:bg-[#101820] px-3 py-2 text-sm"
                    />
                  </div>
                  <div className="space-y-1">
                    <label
                      htmlFor="override-status-select"
                      className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]"
                    >
                      Override Status (if overriding)
                    </label>
                    <select
                      id="override-status-select"
                      value={overrideStatus}
                      onChange={(e) => setOverrideStatus(e.target.value as TriageStatus)}
                      className="w-full rounded-lg border border-[#354B60]/25 dark:border-[#B8D0DE]/20 bg-white dark:bg-[#101820] px-3 py-2 text-sm"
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
                    placeholder="Document verification reasoning or remediation ticket reference..."
                    className="w-full rounded-lg border border-[#354B60]/25 dark:border-[#B8D0DE]/20 bg-white dark:bg-[#101820] px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2.5">
                  <Button
                    type="button"
                    disabled={submittingDecision}
                    onClick={() => void handleDecision("approve")}
                    data-testid="approve-decision-btn"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    <span>
                      {submittingDecision ? "Saving..." : "Approve Automated Verdict"}
                    </span>
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={submittingDecision}
                    onClick={() => void handleDecision("override")}
                    data-testid="override-decision-btn"
                  >
                    <span>Override Status</span>
                  </Button>
                </div>
              </Card>
            </>
          ) : (
            <Card className="p-8 text-center text-sm text-[#354B60] dark:text-[#B8D0DE]/80">
              Select a finding on the left to inspect source context and evidence.
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
