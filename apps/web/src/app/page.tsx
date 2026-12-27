"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  CheckCircle2,
  FlaskConical,
  Play,
  ShieldAlert,
  Sparkles,
  Upload,
} from "lucide-react";
import { fetchOverview, runCuratedDemo } from "@/lib/api";
import type { OverviewStats } from "@/lib/types";
import { formatUtcTimestamp } from "@/lib/utils";
import {
  Button,
  Card,
  ErrorBanner,
  GlassPill,
  Skeleton,
} from "@/components/ui-primitives";

export default function OverviewPage() {
  const router = useRouter();
  const [data, setData] = useState<OverviewStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [demoLoading, setDemoLoading] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const ov = await fetchOverview();
      setData(ov);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleLaunchDemo = async (demoId: "semgrep_demo" | "codeql_demo") => {
    setDemoLoading(demoId);
    setError(null);
    try {
      const run = await runCuratedDemo(demoId);
      router.push(`/studio?runId=${encodeURIComponent(run.id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo run failed.");
      setDemoLoading(null);
    }
  };

  const metrics = data?.benchmark_summary.metrics;

  return (
    <div className="space-y-6">
      {/* Hero Summary */}
      <Card className="fpk-hero-glow p-6 sm:p-8 border-[#354B60]/30 dark:border-[#B8D0DE]/25">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div className="space-y-3 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <GlassPill className="font-mono">Deterministic AST Verification</GlassPill>
              <GlassPill className="font-mono">Human Sign-Off Required</GlassPill>
            </div>
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-[#101820] dark:text-[#F0F5F7]">
              Evidence-First SARIF Triage &amp; False Positive Verification
            </h1>
            <p className="text-sm sm:text-base text-[#354B60] dark:text-[#B8D0DE] leading-relaxed">
              Ingest Semgrep or CodeQL SARIF 2.1.0 reports, inspect local source safely, verify
              rule-specific sinks with pure-AST checks, and require explicit human approval before
              any finding is closed.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              onClick={() => void handleLaunchDemo("semgrep_demo")}
              disabled={demoLoading !== null}
              data-testid="launch-semgrep-demo"
            >
              <Play className="h-4 w-4" />
              <span>
                {demoLoading === "semgrep_demo" ? "Running Semgrep Demo..." : "Run Semgrep Demo"}
              </span>
            </Button>
            <Button
              variant="secondary"
              onClick={() => void handleLaunchDemo("codeql_demo")}
              disabled={demoLoading !== null}
            >
              <Sparkles className="h-4 w-4" />
              <span>
                {demoLoading === "codeql_demo" ? "Running CodeQL Demo..." : "Run CodeQL Demo"}
              </span>
            </Button>
            <Link href="/import">
              <Button variant="secondary">
                <Upload className="h-4 w-4" />
                <span>Import SARIF</span>
              </Button>
            </Link>
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {/* KPI Cards */}
      <section aria-label="Triage KPI Counts" className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {loading || !data ? (
          Array.from({ length: 5 }).map((_, idx) => (
            <Card key={idx} className="p-4 space-y-2">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-8 w-16" />
            </Card>
          ))
        ) : (
          <>
            <Card className="p-4">
              <div className="text-xs uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/80">
                Imported
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums" data-testid="kpi-imported">
                {data.imported_findings}
              </div>
              <div className="mt-1 text-xs font-mono text-[#354B60] dark:text-[#7394AC]">
                {data.total_runs} runs
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs uppercase tracking-wider text-[#9F1239] dark:text-[#FDA4AF]">
                Confirmed
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#E11D48]">
                {data.confirmed}
              </div>
              <div className="mt-1 text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                Verified unsafe sink
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs uppercase tracking-wider text-[#115E59] dark:text-[#5EEAD4]">
                Likely False Positive
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#0D9488]">
                {data.likely_false_positive}
              </div>
              <div className="mt-1 text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                Needs human sign-off
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs uppercase tracking-wider text-[#92400E] dark:text-[#FCD34D]">
                Needs Review
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#D97706]">
                {data.needs_review}
              </div>
              <div className="mt-1 text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                Refused / ambiguous
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/80">
                Human Approved
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#7394AC]">
                {data.human_approved}
              </div>
              <div className="mt-1 text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/75">
                {data.human_overridden} overridden
              </div>
            </Card>
          </>
        )}
      </section>

      {/* Paired Benchmark Metrics & Recent Runs */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-[#7394AC]" />
              <h2 className="text-base font-semibold">Live Benchmark Suite</h2>
            </div>
            <Link
              href="/verifiers"
              className="text-xs font-medium text-[#7394AC] hover:underline inline-flex items-center gap-1"
            >
              Details <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          {loading || !metrics ? (
            <div className="space-y-2">
              <Skeleton className="h-5 w-full" />
              <Skeleton className="h-5 w-3/4" />
              <Skeleton className="h-5 w-2/3" />
            </div>
          ) : (
            <div className="space-y-3 text-sm">
              <p className="text-xs text-[#354B60] dark:text-[#B8D0DE]/85">
                Real AST execution across curated vulnerable, patched, and ambiguous Python cases.
              </p>
              <div className="grid grid-cols-2 gap-2.5 font-mono text-xs">
                <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                  <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Passed</div>
                  <div className="text-base font-semibold mt-0.5">
                    {metrics.passed_cases}/{metrics.total_cases}
                  </div>
                </div>
                <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                  <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Precision / Recall</div>
                  <div className="text-base font-semibold mt-0.5">
                    {metrics.precision !== null ? `${(metrics.precision * 100).toFixed(0)}%` : "N/A"} /{" "}
                    {metrics.recall !== null ? `${(metrics.recall * 100).toFixed(0)}%` : "N/A"}
                  </div>
                </div>
                <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                  <div className="text-[#354B60] dark:text-[#B8D0DE]/70">TP / TN</div>
                  <div className="text-base font-semibold mt-0.5">
                    {metrics.true_positives} / {metrics.true_negatives}
                  </div>
                </div>
                <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                  <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Refusals Caught</div>
                  <div className="text-base font-semibold mt-0.5">
                    {metrics.expected_refusals_caught} ({(metrics.refusal_rate * 100).toFixed(0)}%)
                  </div>
                </div>
              </div>
            </div>
          )}
        </Card>

        <Card className="p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-[#7394AC]" />
              <h2 className="text-base font-semibold">Recent Triage Runs</h2>
            </div>
            <Link
              href="/studio"
              className="text-xs font-medium text-[#7394AC] hover:underline inline-flex items-center gap-1"
            >
              Open Studio <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : !data || data.recent_runs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#354B60]/30 dark:border-[#B8D0DE]/25 p-8 text-center space-y-3">
              <CheckCircle2 className="h-8 w-8 mx-auto text-[#7394AC]" />
              <div className="text-sm font-medium">No SARIF triage runs persisted yet</div>
              <p className="text-xs text-[#354B60] dark:text-[#B8D0DE]/80 max-w-md mx-auto">
                Launch one of the paired Semgrep/CodeQL benchmark demos above or upload your own
                SARIF 2.1.0 file to start inspecting evidence.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 text-xs uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/75">
                    <th className="py-2 pr-3">SARIF File</th>
                    <th className="py-2 pr-3">Scanner</th>
                    <th className="py-2 pr-3">Confirmed / FP / Review</th>
                    <th className="py-2 pr-3">Approved</th>
                    <th className="py-2 pr-3">Executed</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#354B60]/10 dark:divide-[#B8D0DE]/10">
                  {data.recent_runs.map((run) => (
                    <tr key={run.id} className="hover:bg-[#354B60]/5 dark:hover:bg-[#354B60]/20">
                      <td className="py-2.5 pr-3 font-mono text-xs">{run.sarif_filename}</td>
                      <td className="py-2.5 pr-3 font-mono text-xs">
                        {run.tool_name} {run.tool_version}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-xs">
                        <span className="text-[#E11D48]">{run.summary.confirmed}</span> /{" "}
                        <span className="text-[#0D9488]">{run.summary.likely_false_positive}</span> /{" "}
                        <span className="text-[#D97706]">{run.summary.needs_review}</span>
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-xs">
                        {run.summary.human_approved}/{run.summary.total}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                        {formatUtcTimestamp(run.created_at)}
                      </td>
                      <td className="py-2.5 text-right">
                        <Link
                          href={`/studio?runId=${encodeURIComponent(run.id)}`}
                          className="text-xs font-medium text-[#7394AC] hover:underline"
                        >
                          Inspect
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
