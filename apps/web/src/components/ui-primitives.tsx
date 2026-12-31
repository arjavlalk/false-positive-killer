"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import type { TriageStatus } from "@/lib/types";
import { STATUS_META } from "@/lib/utils";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border border-[#B8D0DE] bg-white text-[#101820] shadow-sm transition-colors",
        "dark:border-[#B8D0DE]/25 dark:bg-[#182430] dark:text-[#F0F5F7]",
        className
      )}
    >
      {children}
    </div>
  );
}

export function StatusBadge({
  status,
  className,
}: {
  status: TriageStatus;
  className?: string;
}) {
  const meta = STATUS_META[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold",
        meta.className,
        className
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          status === "confirmed" && "bg-[#E11D48]",
          status === "likely_false_positive" && "bg-[#0D9488]",
          status === "needs_review" && "bg-[#D97706]",
          status === "not_reproducible" && "bg-[#7394AC]"
        )}
      />
      {meta.label}
    </span>
  );
}

export function GlassPill({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-[#B8D0DE] bg-[#F0F5F7] px-2.5 py-0.5 text-xs font-medium text-[#354B60]",
        "dark:border-[#B8D0DE]/30 dark:bg-[#354B60]/60 dark:text-[#F0F5F7]",
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  variant = "primary",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
}) {
  return (
    <button
      {...props}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7394AC] disabled:pointer-events-none disabled:opacity-50",
        variant === "primary" &&
          "bg-[#354B60] text-[#F0F5F7] hover:bg-[#2A3C4E] dark:bg-[#7394AC] dark:text-[#101820] dark:hover:bg-[#89A7BD] font-semibold shadow-sm",
        variant === "secondary" &&
          "border border-[#B8D0DE] bg-white text-[#101820] hover:bg-[#F0F5F7] dark:border-[#B8D0DE]/30 dark:bg-[#223242] dark:text-[#F0F5F7] dark:hover:bg-[#354B60]",
        variant === "ghost" &&
          "text-[#354B60] hover:bg-[#B8D0DE]/25 dark:text-[#B8D0DE] dark:hover:bg-[#354B60]/50",
        variant === "danger" &&
          "border border-[#FDA4AF] bg-[#FFF1F2] text-[#BE123C] hover:bg-[#FFE4E6] dark:border-[#E11D48]/50 dark:bg-[#E11D48]/20 dark:text-[#FECDD3]",
        className
      )}
    >
      {children}
    </button>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-lg bg-[#B8D0DE]/40 dark:bg-[#354B60]/60",
        className
      )}
    />
  );
}

export function ErrorBanner({
  title = "Error",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#FDA4AF] bg-[#FFF1F2] px-4 py-3 text-sm text-[#BE123C] dark:border-[#E11D48]/50 dark:bg-[#E11D48]/15 dark:text-[#FECDD3]"
    >
      <div>
        <span className="font-semibold">{title}: </span>
        <span>{message}</span>
      </div>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry} className="py-1 text-xs">
          Retry
        </Button>
      )}
    </div>
  );
}
