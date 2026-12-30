import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "e2e-screenshots");

test.describe.serial("PlayForge AI End-to-End", () => {
  test("empty database state renders cleanly on Overview", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
    await expect(page.getByTestId("stat-total-ideas")).toHaveText("0");
    await expect(page.getByText(/No evaluations recorded yet/i)).toBeVisible();
    await expect(page.getByText(/No generated ideas stored yet/i)).toBeVisible();
    expect(consoleErrors).toEqual([]);
  });

  test("navigation, direct routes, browser back/forward, and 404 route", async ({ page }) => {
    await page.goto("/generator");
    await expect(page.getByRole("heading", { name: "AI Generator" })).toBeVisible();

    await page.getByRole("link", { name: "Generation History" }).click();
    await expect(page).toHaveURL(/\/history$/);
    await expect(page.getByRole("heading", { name: "Generation History" })).toBeVisible();

    await page.goBack();
    await expect(page).toHaveURL(/\/generator$/);
    await page.goForward();
    await expect(page).toHaveURL(/\/history$/);

    // Refresh preserves route
    await page.reload();
    await expect(page.getByRole("heading", { name: "Generation History" })).toBeVisible();

    // Unknown route renders 404
    await page.goto("/unknown-route");
    await expect(page.getByRole("heading", { name: "Page Not Found" })).toBeVisible();
    await page.getByRole("link", { name: "Return to Overview" }).click();
    await expect(page).toHaveURL(/\/$/);
  });

  test("generates sample idea, evaluates it, verifies history & captures screenshots", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });

    // 1. Generate a Sample idea
    await page.goto("/generator");
    await page.getByLabel("Genre").selectOption("Sci-Fi");
    await page.getByLabel("Difficulty").selectOption("Hard");
    await page.getByLabel("Maximum Players").fill("4");
    await page.getByLabel("Provider").selectOption("sample");
    await page.getByRole("button", { name: "Generate Game Idea" }).click();

    await expect(page.getByText("ID #1")).toBeVisible();
    await expect(page.getByText("Starbound Chronicles")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "generator.png"), fullPage: true });

    // 2. Evaluate generated saved idea via handoff
    await page.getByRole("button", { name: "Evaluate This Idea" }).click();
    await expect(page).toHaveURL(/\/evaluation$/);
    await expect(page.getByLabel("Saved Game ID (Optional)")).toHaveValue("1");

    await page.getByRole("button", { name: "Run Evaluation" }).click();
    await expect(page.getByTestId("eval-score")).toBeVisible();
    await expect(page.getByText("Report #1", { exact: true })).toBeVisible();
    await expect(page.getByText("Evaluation Limitations")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "evaluation.png"), fullPage: true });

    // 3. History filtering and detail view
    await page.getByRole("link", { name: "Generation History" }).click();
    await expect(page).toHaveURL(/\/history$/);
    await expect(page.getByRole("cell", { name: "Starbound Chronicles" })).toBeVisible();
    await page.getByLabel("Filter by genre").selectOption("Sci-Fi");
    await page.getByLabel("Filter by provider").selectOption("sample");
    await page.getByRole("cell", { name: "Starbound Chronicles" }).click();
    await expect(page.getByText(/Report #1 ·/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "history.png"), fullPage: true });

    // 4. Saved Idea Picker loads existing idea on /evaluation
    await page.getByRole("link", { name: "Content Evaluation" }).click();
    await expect(page).toHaveURL(/\/evaluation$/);
    await page.getByLabel("Load Saved Idea").fill("Starbound");
    await page.getByLabel("Select Saved Concept").selectOption("1");
    await expect(page.getByLabel("Title")).toHaveValue("Starbound Chronicles");
    await expect(page.getByText(/Saved Idea Evaluation History/i)).toBeVisible();

    // 5. Overview shows real updated stats
    await page.getByRole("link", { name: "Overview" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("link", { name: "Overview" })).toHaveClass(/active/);
    await expect(page.getByTestId("stat-total-ideas")).toHaveText("1");
    await expect(page.getByTestId("stat-sample-count")).toHaveText("1");
    await expect(page.getByTestId("stat-eval-count")).toHaveText("1");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "overview.png"), fullPage: true });
  });

  test("handles Gemini missing key error explicitly and renders mobile layout", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/generator");
    await page.getByLabel("Provider").selectOption("gemini");
    await page.getByRole("button", { name: "Generate Game Idea" }).click();

    await expect(page.getByText(/HTTP 503/i)).toBeVisible();
    await expect(page.getByText(/GEMINI_API_KEY is not configured/i)).toBeVisible();
    await expect(page.getByRole("button", { name: "Menu" })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "mobile-generator.png"), fullPage: true });
  });

  test("no horizontal overflow across desktop, laptop, tablet, and mobile viewports", async ({ page }) => {
    const viewports = [
      { width: 1440, height: 900, label: "desktop" },
      { width: 1280, height: 800, label: "laptop" },
      { width: 768, height: 1024, label: "tablet" },
      { width: 390, height: 844, label: "mobile" },
    ];
    const routes = ["/", "/generator", "/evaluation", "/history", "/experiments"];

    for (const vp of viewports) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      for (const route of routes) {
        await page.goto(route);
        await page.waitForLoadState("networkidle");
        const hasOverflow = await page.evaluate(
          () => document.documentElement.scrollWidth > document.documentElement.clientWidth
        );
        expect(hasOverflow, `Horizontal overflow on ${route} at ${vp.label} (${vp.width}x${vp.height})`).toBe(false);
      }
    }
  });

  test("experiment lab full sample workflow: create, variant, generate, feedback, compare", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/experiments");
    await expect(page.getByRole("heading", { name: "Experiment Lab" })).toBeVisible();

    await page.getByLabel("Experiment Name").fill("E2E Sample Comparison");
    await page.getByLabel("Objective (Optional)").fill("Verify full feedback loop");
    await page.getByRole("button", { name: "Create Experiment" }).click();

    await expect(page.getByRole("heading", { name: "E2E Sample Comparison" })).toBeVisible();

    await page.getByLabel("Variant Name").fill("Sample V1");
    await page.getByRole("button", { name: "Add Variant" }).click();
    await expect(page.getByText(/Variant added with reproducible/i)).toBeVisible();

    await page.getByRole("button", { name: "Generate & Evaluate" }).click();
    await expect(page.getByText(/and evaluated \(/i)).toBeVisible();

    await page.getByLabel(/Tester Label/i).fill("E2E-Tester");
    await page.getByLabel(/Written Feedback/i).fill("Clear hook for testing.");
    await page.getByRole("button", { name: "Submit Feedback" }).click();

    await expect(page.getByText("Player feedback recorded.")).toBeVisible();
    await expect(page.getByText("E2E-Tester")).toBeVisible();
    await expect(page.getByText(/100% \(n=1\)/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "experiments.png"), fullPage: true });
  });
});
