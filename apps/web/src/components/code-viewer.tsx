"use client";

import React from "react";
import { FileCode } from "lucide-react";
import type { SourceContext } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Card } from "@/components/ui-primitives";

export function CodeViewer({ context }: { context: SourceContext }) {
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 bg-[#F0F5F7]/80 dark:bg-[#101820]/80 px-4 py-2.5">
        <div className="flex items-center gap-2 font-mono text-xs text-[#101820] dark:text-[#F0F5F7]">
          <FileCode className="h-4 w-4 text-[#7394AC]" />
          <span>{context.resolved_path_rel}</span>
          <span className="text-[#354B60] dark:text-[#B8D0DE]/70">
            (L{context.target_start_line}
            {context.target_end_line !== context.target_start_line
              ? `-L${context.target_end_line}`
              : ""}
            )
          </span>
        </div>
        <span className="font-mono text-[11px] rounded-full border border-[#B8D0DE]/25 px-2.5 py-0.5 text-[#354B60] dark:text-[#B8D0DE]">
          SHA-256: {context.file_sha256 ? context.file_sha256.slice(0, 16) : "unavailable"}
        </span>
      </div>

      {context.read_error ? (
        <div className="p-4 text-sm text-[#92400E] dark:text-[#FCD34D] bg-[#D97706]/10">
          {context.read_error}
        </div>
      ) : (
        <div className="overflow-x-auto bg-[#0C131A] text-[#F0F5F7] font-mono text-[13px] leading-6 py-2">
          {context.lines.map((line) => (
            <div
              key={line.line_number}
              className={cn(
                "flex px-4",
                line.is_target
                  ? "bg-[#7394AC]/22 border-l-2 border-[#E11D48]"
                  : "border-l-2 border-transparent hover:bg-white/[0.03]"
              )}
            >
              <span className="w-11 shrink-0 select-none text-right pr-4 text-[#7394AC]/70">
                {line.line_number}
              </span>
              <span className="whitespace-pre">{line.content || " "}</span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
