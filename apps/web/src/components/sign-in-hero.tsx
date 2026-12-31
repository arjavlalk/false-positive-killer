"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";

const AUTH_ERROR_MESSAGES: Record<string, string> = {
  google_not_configured:
    "Google OAuth is not configured yet. Add GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and AUTH_SECRET in environment variables.",
  invalid_state: "Sign-in state expired or did not match. Please try again.",
  access_denied: "Google sign-in was cancelled. Please try again.",
  token_exchange_failed: "Could not complete Google token exchange. Please try again.",
  missing_access_token: "Google did not return an access token. Please try again.",
  userinfo_failed: "Could not load your Google profile. Please try again.",
  missing_email: "A verified Google email address is required to sign in.",
};

export function SignInHero() {
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const err = params.get("auth_error");
    if (!err) return;
    queueMicrotask(() => {
      setAuthError(
        AUTH_ERROR_MESSAGES[err] ??
          "Google sign-in could not be completed. Please try again."
      );
    });
  }, []);

  return (
    <div className="min-h-screen flex flex-col justify-between bg-[#F0F5F7] text-[#101820] dark:bg-[#101820] dark:text-[#F0F5F7]">
      <div className="h-12" />

      <main className="mx-auto flex w-full max-w-md flex-1 flex-col items-center justify-center px-6 py-12">
        <div className="w-full rounded-2xl border border-[#B8D0DE] bg-white p-8 text-center shadow-sm dark:border-[#B8D0DE]/25 dark:bg-[#182430]">
          <div className="mx-auto mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-[#354B60] text-[#F0F5F7]">
            <ShieldCheck className="h-6 w-6" />
          </div>

          <h1 className="text-2xl font-semibold tracking-tight text-[#101820] dark:text-[#F0F5F7]">
            False Positive Killer
          </h1>

          <p className="mt-2 text-sm text-[#354B60] dark:text-[#B8D0DE]">
            Verify security alerts against real code with human sign-off.
          </p>

          <div className="mt-7">
            <a
              href="/api/auth/google"
              data-testid="google-sign-in-btn"
              className="inline-flex w-full items-center justify-center gap-3 rounded-lg bg-[#354B60] px-5 py-2.5 text-sm font-medium text-[#F0F5F7] shadow-sm transition-colors hover:bg-[#283B4D] dark:bg-[#7394AC] dark:text-[#101820] dark:hover:bg-[#B8D0DE]"
            >
              <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
                <path
                  fill="#4285F4"
                  d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
                />
                <path
                  fill="#34A853"
                  d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
                />
                <path
                  fill="#EA4335"
                  d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
                />
              </svg>
              <span>Sign in with Google</span>
            </a>
          </div>

          {authError && (
            <div
              role="alert"
              data-testid="auth-error-banner"
              className="mt-5 rounded-lg border border-[#E11D48]/35 bg-[#FFF1F2] px-3.5 py-2.5 text-left text-xs text-[#9F1239] dark:border-[#E11D48]/50 dark:bg-[#E11D48]/15 dark:text-[#FECDD3]"
            >
              {authError}
            </div>
          )}
        </div>
      </main>

      <footer className="py-4 text-center text-xs text-[#354B60] dark:text-[#B8D0DE]">
        Likely false positive ≠ proven safe · Human sign-off required
      </footer>
    </div>
  );
}
