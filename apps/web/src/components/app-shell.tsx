"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  FileCode2,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Moon,
  ShieldCheck,
  Sun,
  Upload,
} from "lucide-react";
import type { SessionUser } from "@/lib/auth";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/import", label: "Upload Scan", icon: Upload },
  { href: "/studio", label: "Review Alerts", icon: FileCode2 },
  { href: "/verifiers", label: "Checks & Tests", icon: FlaskConical },
  { href: "/reports", label: "Reports", icon: FileText },
];

export function AppShell({
  user,
  children,
}: {
  user: SessionUser;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const [isDark, setIsDark] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    const saved = window.localStorage.getItem("fpk-theme");
    const darkPref = saved === "dark";
    setIsDark(darkPref);
    document.documentElement.classList.toggle("dark", darkPref);
  }, []);

  const toggleTheme = () => {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("fpk-theme", next ? "dark" : "light");
  };

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } finally {
      window.location.assign("/");
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-white dark:bg-[#141F2A] border-b border-[#B8D0DE] dark:border-[#B8D0DE]/20 sticky top-0 z-40">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#354B60] text-[#F0F5F7]">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <span className="text-base font-semibold tracking-tight text-[#101820] dark:text-[#F0F5F7]">
              False Positive Killer
            </span>
          </Link>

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
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                    active
                      ? "bg-[#354B60] text-[#F0F5F7] dark:bg-[#7394AC] dark:text-[#101820]"
                      : "text-[#354B60] hover:bg-[#F0F5F7] dark:text-[#B8D0DE] dark:hover:bg-[#354B60]/50"
                  )}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <div
              className="hidden sm:inline-flex items-center gap-2 rounded-lg border border-[#B8D0DE] bg-[#F0F5F7] px-2.5 py-1 text-xs text-[#101820] dark:border-[#B8D0DE]/30 dark:bg-[#223242] dark:text-[#F0F5F7]"
              title={user.email}
              data-testid="signed-in-user"
            >
              {user.picture ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={user.picture}
                  alt={user.name}
                  referrerPolicy="no-referrer"
                  className="h-4 w-4 rounded-full object-cover"
                />
              ) : null}
              <span className="max-w-[160px] truncate font-medium">{user.email}</span>
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle dark and light mode"
              data-testid="theme-toggle"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#B8D0DE] bg-[#F0F5F7] px-3 py-1.5 text-xs font-medium text-[#101820] hover:bg-[#E2EDF3] dark:border-[#B8D0DE]/30 dark:bg-[#223242] dark:text-[#F0F5F7] dark:hover:bg-[#354B60] transition-colors"
            >
              {isDark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span>{isDark ? "Light" : "Dark"}</span>
            </button>

            <button
              type="button"
              onClick={() => void handleSignOut()}
              disabled={signingOut}
              aria-label="Sign out"
              data-testid="sign-out-btn"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#B8D0DE] bg-white px-2.5 py-1.5 text-xs font-medium text-[#354B60] hover:bg-[#F0F5F7] disabled:opacity-50 dark:border-[#B8D0DE]/30 dark:bg-[#182430] dark:text-[#B8D0DE] dark:hover:bg-[#354B60]/50 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-[1280px] px-4 sm:px-6 py-6">
        {children}
      </main>

      <footer className="border-t border-[#B8D0DE] dark:border-[#B8D0DE]/20 py-3 px-6 text-xs text-[#354B60] dark:text-[#B8D0DE]">
        <div className="mx-auto max-w-[1280px] flex flex-wrap items-center justify-between gap-2">
          <span>Likely false positive ≠ proven safe · Human sign-off required</span>
          <span className="font-mono">v0.1.0 · MIT</span>
        </div>
      </footer>
    </div>
  );
}
