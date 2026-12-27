"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  FileCode2,
  FileText,
  FlaskConical,
  LayoutDashboard,
  Moon,
  ShieldCheck,
  Sun,
  Upload,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { GlassPill } from "@/components/ui-primitives";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/import", label: "Import & Run", icon: Upload },
  { href: "/studio", label: "Triage Studio", icon: FileCode2 },
  { href: "/verifiers", label: "Verifiers & Benchmarks", icon: FlaskConical },
  { href: "/reports", label: "Reports", icon: FileText },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [isDark, setIsDark] = useState(true);

  useEffect(() => {
    const saved = window.localStorage.getItem("fpk-theme");
    const darkPref = saved ? saved === "dark" : true;
    setIsDark(darkPref);
    document.documentElement.classList.toggle("dark", darkPref);
  }, []);

  const toggleTheme = () => {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("fpk-theme", next ? "dark" : "light");
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header className="fpk-hero-glow border-b border-[#354B60]/20 dark:border-[#B8D0DE]/20 sticky top-0 z-40">
        <div className="mx-auto max-w-[1440px] px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link href="/" className="flex items-center gap-2.5 group">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#B8D0DE]/30 bg-[#354B60]/50 text-[#F0F5F7] shadow-sm dark:text-[#B8D0DE]">
                <ShieldCheck className="h-5 w-5 text-[#7394AC]" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-base font-semibold tracking-tight text-[#101820] dark:text-[#F0F5F7]">
                    False Positive Killer
                  </span>
                  <span className="font-mono text-[11px] rounded-full border border-[#B8D0DE]/30 bg-[#7394AC]/20 px-2 py-0.5 text-[#101820] dark:text-[#B8D0DE]">
                    v0.1.0
                  </span>
                </div>
                <p className="text-xs text-[#354B60] dark:text-[#B8D0DE]/80">
                  Deterministic SARIF 2.1.0 Verification Studio
                </p>
              </div>
            </Link>
          </div>

          <nav className="flex flex-wrap items-center gap-1" aria-label="Primary Navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-all",
                    active
                      ? "bg-[#7394AC]/25 text-[#101820] border border-[#7394AC]/50 dark:text-[#F0F5F7]"
                      : "text-[#354B60] hover:bg-[#354B60]/10 dark:text-[#B8D0DE] dark:hover:bg-[#354B60]/35 border border-transparent"
                  )}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <GlassPill className="hidden xl:inline-flex font-mono">
              AST-Only · Host Exec Disabled
            </GlassPill>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle dark and light mode"
              data-testid="theme-toggle"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#354B60]/25 bg-white/70 px-2.5 py-1.5 text-xs font-medium text-[#101820] hover:bg-white dark:border-[#B8D0DE]/25 dark:bg-[#354B60]/45 dark:text-[#F0F5F7] dark:hover:bg-[#354B60]/70 transition-colors"
            >
              {isDark ? <Sun className="h-3.5 w-3.5 text-[#B8D0DE]" /> : <Moon className="h-3.5 w-3.5 text-[#354B60]" />}
              <span>{isDark ? "Light" : "Dark"}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-[1440px] px-4 sm:px-6 py-6">
        {children}
      </main>

      <footer className="border-t border-[#354B60]/15 dark:border-[#B8D0DE]/15 py-4 px-6 text-xs text-[#354B60] dark:text-[#B8D0DE]/75">
        <div className="mx-auto max-w-[1440px] flex flex-wrap items-center justify-between gap-2">
          <span>
            Core Truth Principle: <strong className="font-semibold">likely_false_positive ≠ proven safe</strong>. Human sign-off required before closure.
          </span>
          <span className="font-mono">MIT Open Source · Pure-AST Verification</span>
        </div>
      </footer>
    </div>
  );
}
