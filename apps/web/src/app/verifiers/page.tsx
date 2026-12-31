"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { fetchBenchmarksAndVerifiers } from "@/lib/api";
import type { VerifiersAndBenchmarkResponse } from "@/lib/types";
import {
  Card,
  ErrorBanner,
  GlassPill,
  Skeleton,
  StatusBadge,
} from "@/components/ui-primitives";

export default function VerifiersPage() {
  const [data, setData] = useState<VerifiersAndBenchmarkResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchBenchmarksAndVerifiers();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load checks.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const m = data?.benchmark.metrics;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Checks &amp; Self-Tests</h1>

      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      <Card className="p-5 space-y-3">
        <h2 className="text-sm font-semibold">Built-In Code Checks</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {loading || !data
            ? Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-16 w-full" />
              ))
            : data.verifiers.map((v) => (
                <div
                  key={v.verifier_id}
                  className="rounded-lg border border-[#B8D0DE] dark:border-[#B8D0DE]/20 bg-[#F0F5F7] dark:bg-[#141F2A] p-3.5 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm font-semibold">{v.verifier_id}</span>
                    <div className="flex items-center gap-1.5">
                      {v.cwe_ids.map((cwe) => (
                        <GlassPill key={cwe} className="font-mono text-[11px]">
                          {cwe}
                        </GlassPill>
                      ))}
                    </div>
                  </div>
                  <p className="text-xs text-[#354B60] dark:text-[#B8D0DE]">{v.description}</p>
                </div>
              ))}
        </div>
      </Card>

      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Self-Test Results</h2>
          {m && (
            <div className="flex flex-wrap gap-3 font-mono text-xs">
              <span>Passed: {m.passed_cases}/{m.total_cases}</span>
              <span>Accuracy: {m.precision !== null ? `${(m.precision * 100).toFixed(0)}%` : "N/A"}</span>
              <span>Refusals: {m.expected_refusals_caught}</span>
            </div>
          )}
        </div>

        {loading || !data ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#B8D0DE] dark:border-[#B8D0DE]/20 text-[#354B60] dark:text-[#B8D0DE]">
                  <th className="py-2 pr-3 font-medium">Test Case</th>
                  <th className="py-2 pr-3 font-medium">Scanner</th>
                  <th className="py-2 pr-3 font-medium">Expected</th>
                  <th className="py-2 pr-3 font-medium">Actual</th>
                  <th className="py-2 font-medium">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#B8D0DE]/50 dark:divide-[#B8D0DE]/10">
                {data.benchmark.cases.map((c) => (
                  <tr key={c.case_id} className="hover:bg-[#F0F5F7] dark:hover:bg-[#223242]/50">
                    <td className="py-2.5 pr-3">
                      <div className="font-medium">{c.title}</div>
                      <div className="font-mono text-[11px] text-[#354B60] dark:text-[#B8D0DE]">
                        {c.file_uri}:{c.line}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{c.tool}</td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge status={c.expected_status} />
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge status={c.actual_status} />
                    </td>
                    <td className="py-2.5">
                      {c.passed ? (
                        <span className="inline-flex items-center gap-1 text-[#0F766E] dark:text-[#5EEAD4] font-semibold">
                          <CheckCircle2 className="h-3.5 w-3.5" /> PASS
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[#BE123C] dark:text-[#FDA4AF] font-semibold">
                          <XCircle className="h-3.5 w-3.5" /> FAIL
                        </span>
                      )}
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
