"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle2, Play, Upload } from "lucide-react";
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
  const [demoLoading, setDemoLoading] = useState(false);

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

  const handleLaunchDemo = async () => {
    setDemoLoading(true);
    setError(null);
    try {
      const run = await runCuratedDemo("semgrep_demo");
      router.push(`/studio?runId=${encodeURIComponent(run.id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sample run failed.");
      setDemoLoading(false);
    }
  };

  const metrics = data?.benchmark_summary.metrics;

  return (
    <div className="space-y-6">
      {/* Clean Header & Primary Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-[#101820] dark:text-[#F0F5F7]">
            Verify security alerts against real code
          </h1>
          <p className="text-sm text-[#354B60] dark:text-[#B8D0DE]">
            Separate real bugs from false alarms before anyone closes an alert.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            onClick={() => void handleLaunchDemo()}
            disabled={demoLoading}
            data-testid="launch-semgrep-demo"
          >
            <Play className="h-4 w-4" />
            <span>{demoLoading ? "Running..." : "Run Sample Scan"}</span>
          </Button>
          <Link href="/import">
            <Button variant="secondary">
              <Upload className="h-4 w-4" />
              <span>Upload Scan</span>
            </Button>
          </Link>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {/* Unified Summary Strip */}
      <Card className="p-5">
        {loading || !data ? (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            {Array.from({ length: 5 }).map((_, idx) => (
              <div key={idx} className="space-y-2">
                <Skeleton className="h-4 w-20" />
                <Skeleton className="h-8 w-14" />
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-6 md:divide-x md:divide-[#B8D0DE] dark:md:divide-[#B8D0DE]/20">
            <div>
              <div className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]">
                Total Alerts
              </div>
              <div className="mt-1 text-3xl font-semibold tabular-nums" data-testid="kpi-imported">
                {data.imported_findings}
              </div>
            </div>
            <div className="md:pl-6">
              <div className="text-xs font-medium text-[#BE123C] dark:text-[#FECDD3]">
                Real Bugs
              </div>
              <div className="mt-1 text-3xl font-semibold tabular-nums text-[#BE123C] dark:text-[#FDA4AF]">
                {data.confirmed}
              </div>
            </div>
            <div className="md:pl-6">
              <div className="text-xs font-medium text-[#0F766E] dark:text-[#99F6E4]">
                False Alarms
              </div>
              <div className="mt-1 text-3xl font-semibold tabular-nums text-[#0F766E] dark:text-[#5EEAD4]">
                {data.likely_false_positive}
              </div>
            </div>
            <div className="md:pl-6">
              <div className="text-xs font-medium text-[#B45309] dark:text-[#FDE68A]">
                Needs Human
              </div>
              <div className="mt-1 text-3xl font-semibold tabular-nums text-[#B45309] dark:text-[#FCD34D]">
                {data.needs_review}
              </div>
            </div>
            <div className="md:pl-6">
              <div className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE]">
                Signed Off
              </div>
              <div className="mt-1 text-3xl font-semibold tabular-nums text-[#354B60] dark:text-[#F0F5F7]">
                {data.human_approved}
              </div>
            </div>
          </div>
        )}
      </Card>

      {/* Recent Scans Table */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold">Recent Scans</h2>
          {metrics && (
            <Link
              href="/verifiers"
              className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE] hover:underline"
            >
              Self-Tests: <span className="font-mono font-semibold">{metrics.passed_cases}/{metrics.total_cases}</span> passing
            </Link>
          )}
        </div>

        {loading ? (
          <div className="space-y-2">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : !data || data.recent_runs.length === 0 ? (
          <div className="py-10 text-center space-y-3">
            <CheckCircle2 className="h-8 w-8 mx-auto text-[#354B60] dark:text-[#7394AC]" />
            <div className="text-sm font-medium">No scans checked yet</div>
            <Button
              variant="secondary"
              onClick={() => void handleLaunchDemo()}
              disabled={demoLoading}
            >
              <Play className="h-4 w-4" />
              <span>Run Sample Scan</span>
            </Button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#B8D0DE] dark:border-[#B8D0DE]/20 text-xs text-[#354B60] dark:text-[#B8D0DE]">
                  <th className="py-2.5 pr-4 font-medium">Scan File</th>
                  <th className="py-2.5 pr-4 font-medium">Scanner</th>
                  <th className="py-2.5 pr-4 font-medium">Real Bugs</th>
                  <th className="py-2.5 pr-4 font-medium">False Alarms</th>
                  <th className="py-2.5 pr-4 font-medium">Signed Off</th>
                  <th className="py-2.5 pr-4 font-medium">When</th>
                  <th className="py-2.5 text-right"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#B8D0DE]/50 dark:divide-[#B8D0DE]/10">
                {data.recent_runs.map((run) => (
                  <tr key={run.id} className="hover:bg-[#F0F5F7] dark:hover:bg-[#223242]/50">
                    <td className="py-3 pr-4 font-mono text-xs font-medium">{run.sarif_filename}</td>
                    <td className="py-3 pr-4 text-xs">{run.tool_name}</td>
                    <td className="py-3 pr-4 font-mono text-xs font-semibold text-[#BE123C] dark:text-[#FDA4AF]">
                      {run.summary.confirmed}
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs font-semibold text-[#0F766E] dark:text-[#5EEAD4]">
                      {run.summary.likely_false_positive}
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs">
                      {run.summary.human_approved}/{run.summary.total}
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs text-[#354B60] dark:text-[#B8D0DE]">
                      {formatUtcTimestamp(run.created_at)}
                    </td>
                    <td className="py-3 text-right">
                      <Link
                        href={`/studio?runId=${encodeURIComponent(run.id)}`}
                        className="text-xs font-semibold text-[#354B60] dark:text-[#7394AC] hover:underline"
                      >
                        Review →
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
  );
}
