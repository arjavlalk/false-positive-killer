"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Cpu, ShieldAlert, UserCheck } from "lucide-react";
import type { PersistedFinding } from "@/lib/types";
import { Card, StatusBadge } from "@/components/ui-primitives";
import { formatUtcTimestamp } from "@/lib/utils";

export function FourColumnCard({ item }: { item: PersistedFinding }) {
  const { finding, outcome, human_decision: decision } = item;

  return (
    <div className="space-y-3" data-testid="four-column-card">
      {outcome.status === "likely_false_positive" && (
        <div
          role="note"
          data-testid="false-positive-safety-notice"
          className="flex items-center gap-2 rounded-xl border border-[#D97706]/50 bg-[#D97706]/10 px-3.5 py-2.5 text-xs text-[#92400E] dark:text-[#FDE68A]"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 text-[#D97706]" />
          <span>
            <strong>Likely false positive ≠ proven safe.</strong> Human sign-off required before suppressing.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
        <Card className="p-3.5 flex flex-col justify-between gap-2.5">
          <div className="space-y-1.5">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>1. Scanner</span>
            </div>
            <p className="text-xs leading-relaxed text-[#101820] dark:text-[#F0F5F7]">
              {finding.message}
            </p>
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            {finding.tool} · {finding.severity.toUpperCase()}
          </div>
        </Card>

        <Card className="p-3.5 flex flex-col justify-between gap-2.5">
          <div className="space-y-1.5">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <Cpu className="h-3.5 w-3.5" />
              <span>2. AST Evidence</span>
            </div>
            <ul className="space-y-1.5">
              {outcome.evidence.length > 0 ? (
                outcome.evidence.map((ev, idx) => (
                  <li
                    key={`${ev.kind}-${idx}`}
                    className="rounded-md border border-[#354B60]/15 dark:border-[#B8D0DE]/15 bg-[#F0F5F7]/70 dark:bg-[#101820]/60 p-1.5 text-xs"
                  >
                    <span className="font-mono text-[10px] uppercase text-[#7394AC] mr-1">
                      [{ev.kind}]
                    </span>
                    {ev.summary}
                  </li>
                ))
              ) : (
                <li className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">No AST sink evidence.</li>
              )}
            </ul>
            {outcome.refusal_reason && (
              <div className="rounded-md border border-[#7394AC]/40 bg-[#7394AC]/15 p-1.5 text-xs">
                <strong>Refusal:</strong> {outcome.refusal_reason}
              </div>
            )}
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            {outcome.verifier_id}
          </div>
        </Card>

        <Card className="p-3.5 flex flex-col justify-between gap-2.5">
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>3. Automated</span>
            </div>
            <div>
              <StatusBadge status={outcome.status} />
            </div>
            <p className="text-xs leading-relaxed text-[#101820] dark:text-[#F0F5F7]">
              {outcome.rationale}
            </p>
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            {outcome.confidence.toUpperCase()}
          </div>
        </Card>

        <Card className="p-3.5 flex flex-col justify-between gap-2.5">
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <UserCheck className="h-3.5 w-3.5" />
              <span>4. Human</span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center rounded-full border border-[#B8D0DE]/30 bg-[#354B60]/15 dark:bg-[#354B60]/50 px-2 py-0.5 text-[11px] font-mono uppercase">
                {decision.state}
              </span>
              {decision.decided_status && (
                <StatusBadge status={decision.decided_status} />
              )}
            </div>
            <div className="text-xs font-medium">{decision.reviewer || "Pending"}</div>
            {decision.note && (
              <p className="text-xs rounded-md border border-[#354B60]/15 dark:border-[#B8D0DE]/15 bg-[#F0F5F7]/70 dark:bg-[#101820]/60 p-1.5">
                {decision.note}
              </p>
            )}
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            {decision.decided_at ? formatUtcTimestamp(decision.decided_at) : "Awaiting sign-off"}
          </div>
        </Card>
      </div>
    </div>
  );
}
