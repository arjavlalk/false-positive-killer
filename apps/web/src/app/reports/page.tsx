"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, ExternalLink, FileCode2, FileText } from "lucide-react";
import { fetchRunDetail, fetchRuns, getReportDownloadUrl } from "@/lib/api";
import type { TriageRunDetail, TriageRunSummary } from "@/lib/types";
import { formatUtcTimestamp } from "@/lib/utils";
import {
  Button,
  Card,
  ErrorBanner,
  GlassPill,
  Skeleton,
  StatusBadge,
} from "@/components/ui-primitives";

export default function ReportsPage() {
  const [runs, setRuns] = useState<TriageRunSummary[]>([]);
  const [selectedRun, setSelectedRun] = useState<TriageRunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const selectRun = useCallback(async (runId: string) => {
    setError(null);
    try {
      const detail = await fetchRunDetail(runId);
      setSelectedRun(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load run report.");
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    fetchRuns()
      .then(async (list) => {
        setRuns(list);
        if (list.length > 0) {
          await selectRun(list[0].id);
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load reports.");
      })
      .finally(() => setLoading(false));
  }, [selectRun]);

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <GlassPill className="font-mono">Reproducible JSON &amp; XSS-Escaped HTML</GlassPill>
        <h1 className="text-2xl font-semibold tracking-tight">Auditable Triage Reports</h1>
        <p className="text-sm text-[#354B60] dark:text-[#B8D0DE]/85">
          Preview cryptographic reproducibility metadata and export self-contained reports with
          strict HTML escaping and human sign-off records.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : runs.length === 0 ? (
        <Card className="p-8 text-center space-y-3">
          <FileText className="h-8 w-8 mx-auto text-[#7394AC]" />
          <div className="text-sm font-medium">No reports available yet</div>
          <Link href="/import">
            <Button variant="secondary">Import or Run a Demo First</Button>
          </Link>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <Card className="lg:col-span-4 p-4 space-y-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/80">
              Completed Runs ({runs.length})
            </h2>
            <div className="space-y-2">
              {runs.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => void selectRun(r.id)}
                  className={`w-full text-left rounded-xl border p-3 transition-colors space-y-1 ${
                    selectedRun?.id === r.id
                      ? "border-[#7394AC] bg-[#7394AC]/15"
                      : "border-[#354B60]/15 dark:border-[#B8D0DE]/15 hover:border-[#7394AC]/50"
                  }`}
                >
                  <div className="font-mono text-xs font-medium">{r.sarif_filename}</div>
                  <div className="font-mono text-[11px] text-[#354B60] dark:text-[#B8D0DE]/75">
                    {r.tool_name} · {r.summary.human_approved}/{r.summary.total} approved
                  </div>
                  <div className="font-mono text-[10px] text-[#354B60] dark:text-[#7394AC]">
                    {formatUtcTimestamp(r.created_at)}
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-8 p-6 space-y-5">
            {selectedRun && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold font-mono">
                      {selectedRun.sarif_filename}
                    </h2>
                    <p className="text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/75">
                      Run ID: {selectedRun.id}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <a
                      href={getReportDownloadUrl(selectedRun.id, "json")}
                      target="_blank"
                      rel="noopener noreferrer"
                      data-testid="reports-download-json"
                    >
                      <Button variant="secondary" className="text-xs">
                        <Download className="h-3.5 w-3.5" />
                        <span>Download JSON</span>
                      </Button>
                    </a>
                    <a
                      href={getReportDownloadUrl(selectedRun.id, "html")}
                      target="_blank"
                      rel="noopener noreferrer"
                      data-testid="reports-download-html"
                    >
                      <Button className="text-xs">
                        <ExternalLink className="h-3.5 w-3.5" />
                        <span>Open Escaped HTML Report</span>
                      </Button>
                    </a>
                  </div>
                </div>

                <div className="rounded-xl border border-[#D97706]/45 bg-[#D97706]/10 p-3 text-xs text-[#92400E] dark:text-[#FDE68A]">
                  <strong>Safety Policy:</strong> {selectedRun.false_positive_disclaimer}
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-3">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Scanner</div>
                    <div className="font-semibold mt-1">
                      {selectedRun.reproducibility.tool_name}{" "}
                      {selectedRun.reproducibility.tool_version}
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-3">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">SARIF SHA-256</div>
                    <div className="font-semibold mt-1 truncate">
                      {selectedRun.reproducibility.sarif_sha256}
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-3">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Files Hashed</div>
                    <div className="font-semibold mt-1">
                      {Object.keys(selectedRun.reproducibility.source_hashes).length}
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-3">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">AI Mode</div>
                    <div className="font-semibold mt-1">{selectedRun.reproducibility.ai_mode}</div>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/75">
                        <th className="py-2 pr-3">Location</th>
                        <th className="py-2 pr-3">Automated</th>
                        <th className="py-2 pr-3">Human Sign-Off</th>
                        <th className="py-2">Reviewer</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#354B60]/10 dark:divide-[#B8D0DE]/10">
                      {selectedRun.findings.map((f) => (
                        <tr key={f.id}>
                          <td className="py-2 pr-3 font-mono">
                            <div>
                              {f.finding.uri}:{f.finding.start_line}
                            </div>
                            <div className="text-[11px] text-[#354B60] dark:text-[#7394AC]">
                              {f.finding.rule_id}
                            </div>
                          </td>
                          <td className="py-2 pr-3">
                            <StatusBadge status={f.outcome.status} />
                          </td>
                          <td className="py-2 pr-3 font-mono uppercase">{f.human_decision.state}</td>
                          <td className="py-2 font-mono">{f.human_decision.reviewer || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="flex justify-end">
                  <Link href={`/studio?runId=${encodeURIComponent(selectedRun.id)}`}>
                    <Button variant="ghost" className="text-xs">
                      <FileCode2 className="h-3.5 w-3.5" />
                      <span>Open in Triage Studio</span>
                    </Button>
                  </Link>
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
