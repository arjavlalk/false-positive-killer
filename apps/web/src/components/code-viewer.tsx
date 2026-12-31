"use client";

import React from "react";
import { FileCode } from "lucide-react";
import type { SourceContext } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Card } from "@/components/ui-primitives";

export function CodeViewer({ context }: { context: SourceContext }) {
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#B8D0DE] dark:border-[#B8D0DE]/20 bg-[#F0F5F7] dark:bg-[#141F2A] px-4 py-2.5">
        <div className="flex items-center gap-2 font-mono text-xs font-medium text-[#101820] dark:text-[#F0F5F7]">
          <FileCode className="h-4 w-4 text-[#354B60] dark:text-[#7394AC]" />
          <span>{context.resolved_path_rel}</span>
          <span className="text-[#354B60] dark:text-[#B8D0DE]">
            (Line {context.target_start_line}
            {context.target_end_line !== context.target_start_line
              ? `-${context.target_end_line}`
              : ""}
            )
          </span>
        </div>
        <span className="font-mono text-[11px] text-[#354B60] dark:text-[#B8D0DE]">
          SHA: {context.file_sha256 ? context.file_sha256.slice(0, 12) : "n/a"}
        </span>
      </div>

      {context.read_error ? (
        <div className="p-4 text-sm text-[#B45309] dark:text-[#FDE68A] bg-[#FFFBEB] dark:bg-[#D97706]/15">
          {context.read_error}
        </div>
      ) : (
        <div className="overflow-x-auto bg-[#101820] text-[#F0F5F7] font-mono text-[13px] leading-6 py-2">
          {context.lines.map((line) => (
            <div
              key={line.line_number}
              className={cn(
                "flex px-4",
                line.is_target
                  ? "bg-[#7394AC]/25 border-l-4 border-[#E11D48]"
                  : "border-l-4 border-transparent"
              )}
            >
              <span className="w-10 shrink-0 select-none text-right pr-4 text-[#B8D0DE]/70">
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
