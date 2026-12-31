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
          className="flex items-center gap-2 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-2.5 text-xs text-[#B45309] dark:border-[#D97706]/50 dark:bg-[#D97706]/15 dark:text-[#FDE68A]"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            <strong>Likely false positive ≠ proven safe.</strong> Human sign-off required before suppressing.
          </span>
        </div>
      )}

      <Card className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 divide-y md:divide-y-0 md:divide-x divide-[#B8D0DE] dark:divide-[#B8D0DE]/20">
        <div className="p-4 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#354B60] dark:text-[#B8D0DE]">
            <ShieldAlert className="h-3.5 w-3.5" />
            <span>1. Scanner Alert</span>
          </div>
          <p className="text-xs leading-relaxed">{finding.message}</p>
          <div className="text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]">
            {finding.tool} · {finding.severity.toUpperCase()}
          </div>
        </div>

        <div className="p-4 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#354B60] dark:text-[#B8D0DE]">
            <Cpu className="h-3.5 w-3.5" />
            <span>2. Code Proof</span>
          </div>
          <ul className="space-y-1.5">
            {outcome.evidence.length > 0 ? (
              outcome.evidence.map((ev, idx) => (
                <li
                  key={`${ev.kind}-${idx}`}
                  className="rounded-md bg-[#F0F5F7] dark:bg-[#101820] p-2 text-xs"
                >
                  {ev.summary}
                </li>
              ))
            ) : (
              <li className="text-xs text-[#354B60] dark:text-[#B8D0DE]">No direct proof found.</li>
            )}
          </ul>
          {outcome.refusal_reason && (
            <div className="rounded-md bg-[#FFFBEB] dark:bg-[#D97706]/15 p-2 text-xs text-[#B45309] dark:text-[#FDE68A]">
              {outcome.refusal_reason}
            </div>
          )}
        </div>

        <div className="p-4 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#354B60] dark:text-[#B8D0DE]">
            <CheckCircle2 className="h-3.5 w-3.5" />
            <span>3. Auto Verdict</span>
          </div>
          <div>
            <StatusBadge status={outcome.status} />
          </div>
          <p className="text-xs leading-relaxed">{outcome.rationale}</p>
        </div>

        <div className="p-4 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#354B60] dark:text-[#B8D0DE]">
            <UserCheck className="h-3.5 w-3.5" />
            <span>4. Your Decision</span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center rounded-full border border-[#B8D0DE] bg-[#F0F5F7] dark:border-[#B8D0DE]/30 dark:bg-[#223242] px-2.5 py-0.5 text-[11px] font-mono uppercase">
              {decision.state}
            </span>
            {decision.decided_status && <StatusBadge status={decision.decided_status} />}
          </div>
          <div className="text-xs font-medium">{decision.reviewer || "Not reviewed yet"}</div>
          {decision.note && (
            <p className="text-xs rounded-md bg-[#F0F5F7] dark:bg-[#101820] p-2">{decision.note}</p>
          )}
          <div className="text-[11px] font-mono text-[#354B60] dark:text-[#B8D0DE]">
            {decision.decided_at ? formatUtcTimestamp(decision.decided_at) : "Pending"}
          </div>
        </div>
      </Card>
    </div>
  );
}
