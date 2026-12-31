import { expect, test } from "@playwright/test";

test("full SARIF triage studio, 4-column card, human decision, theme toggle, and HTML report", async ({
  page,
  request,
}) => {
  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push(msg.text());
    }
  });

  // 1. Overview dashboard (defaults to high-contrast light mode)
  await page.goto("/");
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

  // 4. Lands in Split-Pane Triage Studio with 4-Column Card
  await expect(page).toHaveURL(/\/studio\?runId=/);
  await expect(page.getByTestId("four-column-card")).toBeVisible();

  // Select a likely_false_positive finding via status pill filter
  await page.getByRole("button", { name: "Likely FP", exact: true }).click();
  await expect(page.getByTestId("false-positive-safety-notice")).toBeVisible();
  await expect(page.getByTestId("false-positive-safety-notice")).toContainText(
    "Likely false positive ≠ proven safe"
  );

  // Submit human decision on that finding
  await page.getByLabel("Reviewer Identity").fill("e2e.reviewer");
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
  await expect(page.getByText("e2e.reviewer")).toBeVisible();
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
  expect(reportText).toContain("e2e.reviewer");

  expect(consoleErrors).toEqual([]);
});
