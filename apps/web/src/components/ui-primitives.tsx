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
        "rounded-xl border border-[#354B60]/20 bg-white/90 text-[#101820] shadow-sm transition-colors",
        "dark:border-[#B8D0DE]/20 dark:bg-[#16222E]/90 dark:text-[#F0F5F7]",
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
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide",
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
        "fpk-glass-pill inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium",
        "bg-[#B8D0DE]/20 text-[#101820] dark:bg-[#354B60]/45 dark:text-[#F0F5F7]",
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
        "inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-all",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7394AC] disabled:pointer-events-none disabled:opacity-50",
        variant === "primary" &&
          "bg-[#7394AC] text-[#101820] hover:bg-[#85a4bb] dark:text-[#101820] font-semibold shadow-sm",
        variant === "secondary" &&
          "border border-[#354B60]/30 bg-white text-[#101820] hover:bg-[#F0F5F7] dark:border-[#B8D0DE]/25 dark:bg-[#354B60]/40 dark:text-[#F0F5F7] dark:hover:bg-[#354B60]/70",
        variant === "ghost" &&
          "text-[#354B60] hover:bg-[#354B60]/10 dark:text-[#B8D0DE] dark:hover:bg-[#354B60]/35",
        variant === "danger" &&
          "border border-[#E11D48]/50 bg-[#E11D48]/15 text-[#9F1239] hover:bg-[#E11D48]/25 dark:text-[#FDA4AF]",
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
        "animate-pulse rounded-lg bg-[#354B60]/15 dark:bg-[#B8D0DE]/10",
        className
      )}
    />
  );
}

export function ErrorBanner({
  title = "Action Failed",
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
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E11D48]/45 bg-[#E11D48]/10 px-4 py-3 text-sm text-[#9F1239] dark:text-[#FDA4AF]"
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
