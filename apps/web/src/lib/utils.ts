import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { TriageStatus } from "./types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const STATUS_META: Record<
  TriageStatus,
  { label: string; short: string; className: string }
> = {
  confirmed: {
    label: "Real Bug",
    short: "CONFIRMED",
    className:
      "border-[#FDA4AF] bg-[#FFF1F2] text-[#BE123C] dark:border-[#E11D48]/50 dark:bg-[#E11D48]/20 dark:text-[#FECDD3]",
  },
  likely_false_positive: {
    label: "Likely False Alarm",
    short: "LIKELY FP",
    className:
      "border-[#99F6E4] bg-[#F0FDFA] text-[#0F766E] dark:border-[#0D9488]/50 dark:bg-[#0D9488]/20 dark:text-[#99F6E4]",
  },
  needs_review: {
    label: "Needs Human",
    short: "NEEDS REVIEW",
    className:
      "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309] dark:border-[#D97706]/50 dark:bg-[#D97706]/20 dark:text-[#FDE68A]",
  },
  not_reproducible: {
    label: "Missing File",
    short: "NOT REPRODUCIBLE",
    className:
      "border-[#B8D0DE] bg-[#F0F5F7] text-[#354B60] dark:border-[#7394AC]/50 dark:bg-[#7394AC]/20 dark:text-[#E2EDF3]",
  },
};

export function formatUtcTimestamp(iso: string): string {
  try {
    const dt = new Date(iso);
    return (
      dt.toLocaleString("en-US", {
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        timeZone: "UTC",
        hour12: false,
      }) + " UTC"
    );
  } catch {
    return iso;
  }
}
