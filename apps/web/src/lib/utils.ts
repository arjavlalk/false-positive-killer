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
    label: "Confirmed",
    short: "CONFIRMED",
    className:
      "border-[#E11D48]/45 bg-[#E11D48]/12 text-[#9F1239] dark:text-[#FDA4AF] dark:bg-[#E11D48]/18",
  },
  likely_false_positive: {
    label: "Likely False Positive",
    short: "LIKELY FP",
    className:
      "border-[#0D9488]/45 bg-[#0D9488]/12 text-[#115E59] dark:text-[#5EEAD4] dark:bg-[#0D9488]/18",
  },
  needs_review: {
    label: "Needs Review",
    short: "NEEDS REVIEW",
    className:
      "border-[#D97706]/45 bg-[#D97706]/12 text-[#92400E] dark:text-[#FCD34D] dark:bg-[#D97706]/18",
  },
  not_reproducible: {
    label: "Not Reproducible",
    short: "NOT REPRODUCIBLE",
    className:
      "border-[#7394AC]/45 bg-[#7394AC]/15 text-[#101820] dark:text-[#B8D0DE] dark:bg-[#7394AC]/20",
  },
};

export function formatUtcTimestamp(iso: string): string {
  try {
    const dt = new Date(iso);
    return dt.toLocaleString("en-US", {
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "UTC",
      hour12: false,
    }) + " UTC";
  } catch {
    return iso;
  }
}
