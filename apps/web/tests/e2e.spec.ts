import crypto from "node:crypto";
import { expect, test } from "@playwright/test";

function createTestSessionToken(): string {
  const secret =
    process.env.AUTH_SECRET || "e2e-test-session-secret-not-for-prod";
  const payload = {
    name: "E2E Reviewer",
    email: "e2e.reviewer@example.com",
    exp: Date.now() + 1000 * 60 * 60,
  };
  const payloadB64 = Buffer.from(JSON.stringify(payload), "utf8").toString(
    "base64url"
  );
  const sig = crypto
    .createHmac("sha256", secret)
    .update(payloadB64)
    .digest("base64url");
  return `${payloadB64}.${sig}`;
}

test("Google login gate, SARIF triage studio, human decision, theme toggle, HTML report, and sign out", async ({
  page,
  context,
  request,
}) => {
  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push(msg.text());
    }
  });

  // 0. Unauthenticated visitors see the Sign-In Hero & strict OAuth error handling
  const unauthSession = await request.get("/api/auth/session");
  expect(unauthSession.status()).toBe(200);
  expect(await unauthSession.json()).toEqual({
    authenticated: false,
    user: null,
  });

  await page.goto("/");
  await expect(page.getByTestId("google-sign-in-btn")).toBeVisible();
  await page.getByTestId("google-sign-in-btn").click();
  await expect(page).toHaveURL(/\?auth_error=google_not_configured/);
  await expect(page.getByTestId("auth-error-banner")).toContainText(
    "Google OAuth is not configured yet"
  );

  // Verify CSRF state validation on OAuth callback
  await page.goto("/api/auth/google/callback?state=tampered&code=testcode");
  await expect(page).toHaveURL(/\?auth_error=invalid_state/);

  // Inject valid HMAC-signed HttpOnly session cookie (simulates completed Google OAuth callback)
  await context.addCookies([
    {
      name: "fpk_session",
      value: createTestSessionToken(),
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);

  // 1. Overview dashboard (defaults to high-contrast light mode)
  await page.goto("/");
  await expect(page.getByTestId("signed-in-user")).toContainText(
    "e2e.reviewer@example.com"
  );
  await expect(
    page.getByRole("heading", { name: /Verify security alerts against real code/i })
  ).toBeVisible();
  await expect(page.getByText("20/20")).toBeVisible({ timeout: 15_000 });

  // 2. Toggle Light -> Dark -> Light mode
  const htmlEl = page.locator("html");
  await expect(htmlEl).not.toHaveClass(/dark/);
  await page.getByTestId("theme-toggle").click();
  await expect(htmlEl).toHaveClass(/dark/);
  await page.getByTestId("theme-toggle").click();
  await expect(htmlEl).not.toHaveClass(/dark/);

  // 3. Navigate to Upload Scan & launch Semgrep demo
  await page
    .getByRole("navigation", { name: "Primary Navigation" })
    .getByRole("link", { name: "Upload Scan" })
    .click();
  await expect(page.getByRole("heading", { name: /Upload Scan/i })).toBeVisible();
  await page.getByTestId("demo-btn-semgrep_demo").click();

  // 4. Lands in Split-Pane Triage Studio with 4-Column Card & signed-in email defaulted
  await expect(page).toHaveURL(/\/studio\?runId=/);
  await expect(page.getByTestId("four-column-card")).toBeVisible();
  await expect(page.getByLabel("Reviewer Identity")).toHaveValue(
    "e2e.reviewer@example.com"
  );

  // Select a likely_false_positive finding via status pill filter
  await page.getByRole("button", { name: "Likely FP", exact: true }).click();
  await expect(page.getByTestId("false-positive-safety-notice")).toBeVisible();
  await expect(page.getByTestId("false-positive-safety-notice")).toContainText(
    "Likely false positive ≠ proven safe"
  );

  // Submit human decision on that finding using signed-in identity
  await page
    .getByLabel("Reviewer Audit Note")
    .fill("Verified static parameterized query in E2E suite.");
  await page.getByTestId("approve-decision-btn").click();
  await expect(page.getByTestId("decision-toast")).toContainText(
    "Human sign-off recorded"
  );

  // Reload and verify human decision persisted in DB
  await page.reload();
  await expect(page.getByText("Approved: 1/10")).toBeVisible();
  await page.getByRole("button", { name: "Likely FP", exact: true }).click();
  await expect(
    page
      .getByTestId("four-column-card")
      .getByText("e2e.reviewer@example.com")
  ).toBeVisible();
  await expect(
    page
      .getByTestId("four-column-card")
      .getByText("Verified static parameterized query in E2E suite.")
  ).toBeVisible();

  // Reset filter to All and test keyboard navigation (j / k)
  await page.getByRole("button", { name: "All", exact: true }).click();
  await page.locator("body").press("j");
  await page.locator("body").press("k");

  // 5. Checks & Tests Explorer
  await page.getByRole("link", { name: /^Checks & Tests$/i }).click();
  await expect(page.getByText("sql_injection_ast")).toBeVisible();
  await expect(page.getByText("20/20")).toBeVisible();

  // 6. Reports page & XSS-escaped HTML report download check
  await page.getByRole("link", { name: "Reports" }).click();
  await expect(
    page.getByRole("heading", { name: /Auditable Triage Reports/i })
  ).toBeVisible();
  const htmlHref = await page
    .getByTestId("reports-download-html")
    .getAttribute("href");
  expect(htmlHref).toBeTruthy();

  const reportResp = await request.get(htmlHref!);
  expect(reportResp.status()).toBe(200);
  const reportText = await reportResp.text();
  expect(reportText).toContain("likely_false_positive is NOT proven safe");
  expect(reportText).toContain("e2e.reviewer@example.com");

  // 7. Sign out returns cleanly to Google Sign-In landing page
  await page.getByTestId("sign-out-btn").click();
  await expect(page.getByTestId("google-sign-in-btn")).toBeVisible();

  expect(consoleErrors).toEqual([]);
});
