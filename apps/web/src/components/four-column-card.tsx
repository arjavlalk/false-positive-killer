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
          className="flex items-start gap-2.5 rounded-xl border border-[#D97706]/50 bg-[#D97706]/10 px-4 py-3 text-sm text-[#92400E] dark:text-[#FDE68A]"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-[#D97706]" />
          <div>
            <span className="font-semibold">
              Likely false positive ≠ proven safe.
            </span>{" "}
            Human sign-off required before suppressing or closing this finding in production.
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
        {/* Column 1 */}
        <Card className="p-4 flex flex-col justify-between gap-3">
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>1. Original Scanner Output</span>
            </div>
            <p className="text-sm leading-relaxed text-[#101820] dark:text-[#F0F5F7]">
              {finding.message}
            </p>
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/80 space-y-1">
            <div>Tool: {finding.tool} ({finding.tool_version})</div>
            <div>Severity: {finding.severity.toUpperCase()}</div>
            <div className="truncate">Fingerprint: {finding.fingerprint}</div>
          </div>
        </Card>

        {/* Column 2 */}
        <Card className="p-4 flex flex-col justify-between gap-3">
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <Cpu className="h-3.5 w-3.5" />
              <span>2. Deterministic Verifier Evidence</span>
            </div>
            <ul className="space-y-2 text-sm">
              {outcome.evidence.length > 0 ? (
                outcome.evidence.map((ev, idx) => (
                  <li
                    key={`${ev.kind}-${idx}`}
                    className="rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 bg-[#F0F5F7]/70 dark:bg-[#101820]/60 p-2 text-xs leading-relaxed"
                  >
                    <span className="font-mono text-[11px] uppercase text-[#354B60] dark:text-[#7394AC] mr-1.5">
                      [{ev.kind}]
                    </span>
                    <span>{ev.summary}</span>
                  </li>
                ))
              ) : (
                <li className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
                  No deterministic AST sink/sanitization evidence captured.
                </li>
              )}
            </ul>
            {outcome.refusal_reason && (
              <div className="rounded-lg border border-[#7394AC]/40 bg-[#7394AC]/15 p-2 text-xs">
                <span className="font-semibold">Refusal: </span>
                {outcome.refusal_reason}
              </div>
            )}
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            Plugin: {outcome.verifier_id} v{outcome.verifier_version}
          </div>
        </Card>

        {/* Column 3 */}
        <Card className="p-4 flex flex-col justify-between gap-3">
          <div className="space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>3. Automated Triage</span>
            </div>
            <div>
              <StatusBadge status={outcome.status} />
            </div>
            <p className="text-sm leading-relaxed text-[#101820] dark:text-[#F0F5F7]">
              {outcome.rationale}
            </p>
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            Confidence: {outcome.confidence.toUpperCase()}
          </div>
        </Card>

        {/* Column 4 */}
        <Card className="p-4 flex flex-col justify-between gap-3">
          <div className="space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#354B60] dark:text-[#7394AC]">
              <UserCheck className="h-3.5 w-3.5" />
              <span>4. Human Reviewer Decision</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center rounded-full border border-[#B8D0DE]/30 bg-[#354B60]/15 dark:bg-[#354B60]/50 px-2.5 py-0.5 text-xs font-mono uppercase">
                {decision.state}
              </span>
              {decision.decided_status && (
                <StatusBadge status={decision.decided_status} />
              )}
            </div>
            <div className="text-sm space-y-1">
              <div>
                <span className="text-xs text-[#354B60] dark:text-[#B8D0DE]/75">Reviewer: </span>
                <span className="font-medium">{decision.reviewer || "Awaiting sign-off"}</span>
              </div>
              {decision.note && (
                <p className="text-xs rounded-lg border border-[#354B60]/15 dark:border-[#B8D0DE]/15 bg-[#F0F5F7]/70 dark:bg-[#101820]/60 p-2 leading-relaxed">
                  {decision.note}
                </p>
              )}
            </div>
          </div>
          <div className="pt-2 border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 text-xs font-mono text-[#354B60] dark:text-[#B8D0DE]/80">
            {decision.decided_at
              ? `Decided: ${formatUtcTimestamp(decision.decided_at)}`
              : "Never auto-closed"}
          </div>
        </Card>
      </div>
    </div>
  );
}
