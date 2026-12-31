"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, ExternalLink, FileText } from "lucide-react";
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
      setError(err instanceof Error ? err.message : "Failed to load report.");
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
      <h1 className="text-2xl font-semibold tracking-tight">Auditable Triage Reports</h1>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : runs.length === 0 ? (
        <Card className="p-8 text-center space-y-3">
          <FileText className="h-7 w-7 mx-auto text-[#354B60] dark:text-[#7394AC]" />
          <div className="text-sm font-medium">No reports yet</div>
          <Link href="/import">
            <Button variant="secondary">Upload Scan</Button>
          </Link>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <Card className="lg:col-span-4 p-4 space-y-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#B8D0DE]">
              Scans ({runs.length})
            </h2>
            <div className="space-y-2">
              {runs.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => void selectRun(r.id)}
                  className={`w-full text-left rounded-xl border p-3 transition-colors space-y-1 ${
                    selectedRun?.id === r.id
                      ? "border-[#354B60] bg-[#F0F5F7] dark:border-[#7394AC] dark:bg-[#223242]"
                      : "border-[#B8D0DE]/70 dark:border-[#B8D0DE]/20 hover:bg-[#F0F5F7]/60"
                  }`}
                >
                  <div className="font-mono text-xs font-medium">{r.sarif_filename}</div>
                  <div className="font-mono text-[11px] text-[#354B60] dark:text-[#B8D0DE]">
                    {r.tool_name} · {r.summary.human_approved}/{r.summary.total} signed off
                  </div>
                  <div className="font-mono text-[10px] text-[#354B60] dark:text-[#B8D0DE]">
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

                <div className="rounded-lg border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-xs text-[#B45309] dark:border-[#D97706]/50 dark:bg-[#D97706]/15 dark:text-[#FDE68A]">
                  {selectedRun.false_positive_disclaimer}
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#B8D0DE] dark:border-[#B8D0DE]/20 text-[#354B60] dark:text-[#B8D0DE]">
                        <th className="py-2 pr-3 font-medium">Location</th>
                        <th className="py-2 pr-3 font-medium">Result</th>
                        <th className="py-2 pr-3 font-medium">Sign-Off</th>
                        <th className="py-2 font-medium">Reviewer</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#B8D0DE]/50 dark:divide-[#B8D0DE]/10">
                      {selectedRun.findings.map((f) => (
                        <tr key={f.id}>
                          <td className="py-2.5 pr-3 font-mono">
                            {f.finding.uri}:{f.finding.start_line}
                          </td>
                          <td className="py-2.5 pr-3">
                            <StatusBadge status={f.outcome.status} />
                          </td>
                          <td className="py-2.5 pr-3 font-mono uppercase">{f.human_decision.state}</td>
                          <td className="py-2.5 font-mono">{f.human_decision.reviewer || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
