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
    <div className="space-y-5">
      <h1 className="text-xl font-semibold tracking-tight">Auditable Triage Reports</h1>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : runs.length === 0 ? (
        <Card className="p-8 text-center space-y-3">
          <FileText className="h-7 w-7 mx-auto text-[#7394AC]" />
          <div className="text-sm font-medium">No reports yet</div>
          <Link href="/import">
            <Button variant="secondary">Import or Run Demo</Button>
          </Link>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <Card className="lg:col-span-4 p-4 space-y-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/80">
              Runs ({runs.length})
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
                  <div className="font-mono text-[10px] text-[#7394AC]">
                    {formatUtcTimestamp(r.created_at)}
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-8 p-5 space-y-4">
            {selectedRun && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="font-mono text-base font-semibold">
                    {selectedRun.sarif_filename}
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
                        <span>JSON</span>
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
                        <span>HTML Report</span>
                      </Button>
                    </a>
                  </div>
                </div>

                <div className="rounded-lg border border-[#D97706]/45 bg-[#D97706]/10 px-3 py-2 text-xs text-[#92400E] dark:text-[#FDE68A]">
                  {selectedRun.false_positive_disclaimer}
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs font-mono">
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Scanner</div>
                    <div className="font-semibold mt-0.5">{selectedRun.reproducibility.tool_name}</div>
                  </div>
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">SARIF SHA</div>
                    <div className="font-semibold mt-0.5 truncate">
                      {selectedRun.reproducibility.sarif_sha256}
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">Files</div>
                    <div className="font-semibold mt-0.5">
                      {Object.keys(selectedRun.reproducibility.source_hashes).length}
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 p-2.5">
                    <div className="text-[#354B60] dark:text-[#B8D0DE]/70">AI</div>
                    <div className="font-semibold mt-0.5">{selectedRun.reproducibility.ai_mode}</div>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]/75">
                        <th className="py-2 pr-3">Location</th>
                        <th className="py-2 pr-3">Automated</th>
                        <th className="py-2 pr-3">Human</th>
                        <th className="py-2">Reviewer</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#354B60]/10 dark:divide-[#B8D0DE]/10">
                      {selectedRun.findings.map((f) => (
                        <tr key={f.id}>
                          <td className="py-2 pr-3 font-mono">
                            {f.finding.uri}:{f.finding.start_line}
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
                      <span>Open Studio</span>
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
