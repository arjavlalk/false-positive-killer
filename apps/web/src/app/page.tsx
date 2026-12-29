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
  Upload,
} from "lucide-react";
import { fetchOverview, runCuratedDemo } from "@/lib/api";
import type { OverviewStats } from "@/lib/types";
import { formatUtcTimestamp } from "@/lib/utils";
import {
  Button,
  Card,
  ErrorBanner,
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
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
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
  const total = data?.imported_findings || 0;
  const pct = (n: number) => (total > 0 ? `${Math.round((n / total) * 100)}%` : "0%");

  return (
    <div className="space-y-5">
      {/* Simple Plain-English Hero + 3 Steps */}
      <Card className="fpk-hero-glow p-5 sm:p-6 border-[#354B60]/30 dark:border-[#B8D0DE]/25 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1.5 max-w-2xl">
            <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-[#101820] dark:text-[#F0F5F7]">
              Find out which security alerts are real
            </h1>
            <p className="text-sm text-[#354B60] dark:text-[#B8D0DE]">
              Upload a code scan or run a sample below. We check the code to separate real bugs from false alarms — then you make the final call.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              onClick={() => void handleLaunchDemo("semgrep_demo")}
              disabled={demoLoading !== null}
              data-testid="launch-semgrep-demo"
            >
              <Play className="h-4 w-4" />
              <span>
                {demoLoading === "semgrep_demo" ? "Running..." : "Try Sample Scan"}
              </span>
            </Button>
            <Button
              variant="secondary"
              onClick={() => void handleLaunchDemo("codeql_demo")}
              disabled={demoLoading !== null}
            >
              <span>{demoLoading === "codeql_demo" ? "Running..." : "CodeQL Sample"}</span>
            </Button>
            <Link href="/import">
              <Button variant="secondary">
                <Upload className="h-4 w-4" />
                <span>Upload Scan</span>
              </Button>
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 border-t border-[#354B60]/20 dark:border-[#B8D0DE]/15 text-xs">
          <div className="flex items-center gap-2.5">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#7394AC]/25 font-mono font-semibold text-[#101820] dark:text-[#F0F5F7]">
              1
            </span>
            <div>
              <div className="font-medium text-[#101820] dark:text-[#F0F5F7]">Load a scan</div>
              <div className="text-[#354B60] dark:text-[#B8D0DE]/80">Upload SARIF or click Try Sample Scan</div>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#7394AC]/25 font-mono font-semibold text-[#101820] dark:text-[#F0F5F7]">
              2
            </span>
            <div>
              <div className="font-medium text-[#101820] dark:text-[#F0F5F7]">Code gets checked</div>
              <div className="text-[#354B60] dark:text-[#B8D0DE]/80">Flags real bugs vs. safe patterns</div>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#7394AC]/25 font-mono font-semibold text-[#101820] dark:text-[#F0F5F7]">
              3
            </span>
            <div>
              <div className="font-medium text-[#101820] dark:text-[#F0F5F7]">You approve</div>
              <div className="text-[#354B60] dark:text-[#B8D0DE]/80">Nothing closes without human sign-off</div>
            </div>
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {/* Plain-English KPI Cards */}
      <section aria-label="Alert Counts" className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {loading || !data ? (
          Array.from({ length: 5 }).map((_, idx) => (
            <Card key={idx} className="p-4 space-y-2">
              <Skeleton className="h-4 w-20" />
              <Skeleton className="h-8 w-14" />
            </Card>
          ))
        ) : (
          <>
            <Card className="p-4 border-l-2 border-l-[#7394AC]">
              <div className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]">
                Total Alerts
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums" data-testid="kpi-imported">
                {data.imported_findings}
              </div>
              <div className="mt-0.5 text-[11px] text-[#354B60]/80 dark:text-[#B8D0DE]/65">
                From {data.total_runs} scans
              </div>
            </Card>
            <Card className="p-4 border-l-2 border-l-[#E11D48]">
              <div className="text-xs font-medium text-[#9F1239] dark:text-[#FDA4AF]">
                Real Bugs
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#E11D48]">
                {data.confirmed}
              </div>
              <div className="mt-0.5 text-[11px] text-[#354B60]/80 dark:text-[#B8D0DE]/65">
                Confirmed unsafe
              </div>
            </Card>
            <Card className="p-4 border-l-2 border-l-[#0D9488]">
              <div className="text-xs font-medium text-[#115E59] dark:text-[#5EEAD4]">
                False Alarms
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#0D9488]">
                {data.likely_false_positive}
              </div>
              <div className="mt-0.5 text-[11px] text-[#354B60]/80 dark:text-[#B8D0DE]/65">
                Likely safe pattern
              </div>
            </Card>
            <Card className="p-4 border-l-2 border-l-[#D97706]">
              <div className="text-xs font-medium text-[#92400E] dark:text-[#FCD34D]">
                Needs Human
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#D97706]">
                {data.needs_review}
              </div>
              <div className="mt-0.5 text-[11px] text-[#354B60]/80 dark:text-[#B8D0DE]/65">
                Unclear from code alone
              </div>
            </Card>
            <Card className="p-4 border-l-2 border-l-[#B8D0DE]">
              <div className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]">
                Signed Off
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-[#7394AC]">
                {data.human_approved}
              </div>
              <div className="mt-0.5 text-[11px] text-[#354B60]/80 dark:text-[#B8D0DE]/65">
                Reviewed by a person
              </div>
            </Card>
          </>
        )}
      </section>

      {/* Visual Breakdown Bar */}
      {!loading && data && total > 0 && (
        <div
          aria-label="Alert Breakdown"
          className="h-2.5 w-full rounded-full overflow-hidden flex bg-[#354B60]/20"
        >
          <div style={{ width: pct(data.confirmed) }} className="bg-[#E11D48]" title="Real Bugs" />
          <div style={{ width: pct(data.likely_false_positive) }} className="bg-[#0D9488]" title="False Alarms" />
          <div style={{ width: pct(data.needs_review) }} className="bg-[#D97706]" title="Needs Human" />
          <div style={{ width: pct(data.not_reproducible) }} className="bg-[#7394AC]" title="Missing File" />
        </div>
      )}

      {/* Self-Test Accuracy & Recent Scans */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-[#7394AC]" />
              <h2 className="text-sm font-semibold">Self-Test Accuracy</h2>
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
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                <div className="text-[#354B60] dark:text-[#B8D0DE]/75">Tests Passed</div>
                <div className="text-base font-semibold font-mono mt-0.5">
                  {metrics.passed_cases}/{metrics.total_cases}
                </div>
              </div>
              <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                <div className="text-[#354B60] dark:text-[#B8D0DE]/75">Accuracy</div>
                <div className="text-base font-semibold font-mono mt-0.5">
                  {metrics.precision !== null ? `${(metrics.precision * 100).toFixed(0)}%` : "N/A"}
                </div>
              </div>
              <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                <div className="text-[#354B60] dark:text-[#B8D0DE]/75">Bugs Caught</div>
                <div className="text-base font-semibold font-mono mt-0.5 text-[#E11D48]">
                  {metrics.true_positives}
                </div>
              </div>
              <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                <div className="text-[#354B60] dark:text-[#B8D0DE]/75">False Alarms Caught</div>
                <div className="text-base font-semibold font-mono mt-0.5 text-[#0D9488]">
                  {metrics.true_negatives}
                </div>
              </div>
            </div>
          )}
        </Card>

        <Card className="p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-[#7394AC]" />
              <h2 className="text-sm font-semibold">Recent Scans</h2>
            </div>
            <Link
              href="/studio"
              className="text-xs font-medium text-[#7394AC] hover:underline inline-flex items-center gap-1"
            >
              Review Alerts <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : !data || data.recent_runs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#354B60]/30 dark:border-[#B8D0DE]/25 p-6 text-center space-y-2">
              <CheckCircle2 className="h-7 w-7 mx-auto text-[#7394AC]" />
              <div className="text-sm font-medium">No scans yet</div>
              <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                Click &ldquo;Try Sample Scan&rdquo; above to see how alerts are checked.
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                    <th className="py-2 pr-3 font-medium">Scan File</th>
                    <th className="py-2 pr-3 font-medium">Scanner</th>
                    <th className="py-2 pr-3 font-medium">Real / False / Review</th>
                    <th className="py-2 pr-3 font-medium">Signed Off</th>
                    <th className="py-2 pr-3 font-medium">When</th>
                    <th className="py-2 text-right"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#354B60]/10 dark:divide-[#B8D0DE]/10">
                  {data.recent_runs.map((run) => (
                    <tr key={run.id} className="hover:bg-[#354B60]/5 dark:hover:bg-[#354B60]/20">
                      <td className="py-2.5 pr-3 font-mono text-xs">{run.sarif_filename}</td>
                      <td className="py-2.5 pr-3 font-mono text-xs">{run.tool_name}</td>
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
                          Open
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
