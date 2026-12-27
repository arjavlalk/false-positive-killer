"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Cpu, FlaskConical, ShieldCheck, XCircle } from "lucide-react";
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
      setError(err instanceof Error ? err.message : "Failed to load verifiers.");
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
      <div className="space-y-2">
        <GlassPill className="font-mono">Pure-AST RuleVerifier Plugins · Zero Host Exec</GlassPill>
        <h1 className="text-2xl font-semibold tracking-tight">
          Deterministic Verifiers &amp; Benchmark Suite
        </h1>
        <p className="text-sm text-[#354B60] dark:text-[#B8D0DE]/85">
          All counts and precision/recall/refusal figures below are computed live from real AST
          verifier runs over paired vulnerable, patched, and ambiguous Python fixtures.
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {/* Registered Plugins */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-[#7394AC]" />
          <h2 className="text-base font-semibold">Registered RuleVerifier Plugins</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {loading || !data
            ? Array.from({ length: 4 }).map((_, i) => (
                <Card key={i} className="p-4 space-y-2">
                  <Skeleton className="h-5 w-48" />
                  <Skeleton className="h-12 w-full" />
                </Card>
              ))
            : data.verifiers.map((v) => (
                <Card key={v.verifier_id} className="p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm font-semibold text-[#101820] dark:text-[#F0F5F7]">
                      {v.verifier_id}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {v.cwe_ids.map((cwe) => (
                        <GlassPill key={cwe} className="font-mono text-[11px]">
                          {cwe}
                        </GlassPill>
                      ))}
                      <GlassPill className="font-mono text-[11px]">v{v.version}</GlassPill>
                    </div>
                  </div>
                  <p className="text-xs leading-relaxed text-[#354B60] dark:text-[#B8D0DE]/85">
                    {v.description}
                  </p>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {v.supported_rules.map((rule) => (
                      <span
                        key={rule}
                        className="font-mono text-[11px] rounded border border-[#354B60]/20 dark:border-[#B8D0DE]/20 px-2 py-0.5 text-[#354B60] dark:text-[#B8D0DE]/80"
                      >
                        {rule}
                      </span>
                    ))}
                  </div>
                </Card>
              ))}
        </div>
      </section>

      {/* Live Benchmark Results */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <FlaskConical className="h-4 w-4 text-[#7394AC]" />
          <h2 className="text-base font-semibold">Live Ground-Truth Benchmark Matrix</h2>
        </div>

        {loading || !m || !data ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
              <Card className="p-3.5">
                <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">Passed</div>
                <div className="text-xl font-semibold font-mono mt-1">
                  {m.passed_cases}/{m.total_cases}
                </div>
              </Card>
              <Card className="p-3.5">
                <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">True Positives</div>
                <div className="text-xl font-semibold font-mono mt-1 text-[#E11D48]">
                  {m.true_positives}
                </div>
              </Card>
              <Card className="p-3.5">
                <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">True Negatives</div>
                <div className="text-xl font-semibold font-mono mt-1 text-[#0D9488]">
                  {m.true_negatives}
                </div>
              </Card>
              <Card className="p-3.5">
                <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">FP / FN</div>
                <div className="text-xl font-semibold font-mono mt-1">
                  {m.false_positives} / {m.false_negatives}
                </div>
              </Card>
              <Card className="p-3.5">
                <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">Precision / Recall</div>
                <div className="text-xl font-semibold font-mono mt-1">
                  {m.precision !== null ? m.precision.toFixed(2) : "N/A"} /{" "}
                  {m.recall !== null ? m.recall.toFixed(2) : "N/A"}
                </div>
              </Card>
              <Card className="p-3.5">
                <div className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">Refusal Rate</div>
                <div className="text-xl font-semibold font-mono mt-1 text-[#D97706]">
                  {(m.refusal_rate * 100).toFixed(0)}% ({m.expected_refusals_caught})
                </div>
              </Card>
            </div>

            <Card className="p-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/75">
                    <th className="py-2 pr-3">Case</th>
                    <th className="py-2 pr-3">Category / Tool</th>
                    <th className="py-2 pr-3">Expected</th>
                    <th className="py-2 pr-3">Actual</th>
                    <th className="py-2 pr-3">Class</th>
                    <th className="py-2">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#354B60]/10 dark:divide-[#B8D0DE]/10">
                  {data.benchmark.cases.map((c) => (
                    <tr key={c.case_id} className="hover:bg-[#354B60]/5 dark:hover:bg-[#354B60]/20">
                      <td className="py-2.5 pr-3">
                        <div className="font-medium">{c.title}</div>
                        <div className="font-mono text-[11px] text-[#354B60] dark:text-[#7394AC]">
                          {c.file_uri}:{c.line}
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        {c.category} · {c.tool}
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge status={c.expected_status} />
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge status={c.actual_status} />
                      </td>
                      <td className="py-2.5 pr-3 font-mono">{c.classification}</td>
                      <td className="py-2.5">
                        {c.passed ? (
                          <span className="inline-flex items-center gap-1 text-[#0D9488] font-medium">
                            <CheckCircle2 className="h-3.5 w-3.5" /> PASS
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[#E11D48] font-medium">
                            <XCircle className="h-3.5 w-3.5" /> FAIL
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>

            <div className="flex items-center gap-2 text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/70">
              <ShieldCheck className="h-4 w-4 text-[#7394AC]" />
              <span>Manifest SHA-256: {data.benchmark.manifest_sha256}</span>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
