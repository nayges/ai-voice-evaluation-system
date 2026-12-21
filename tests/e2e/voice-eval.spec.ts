import { expect, test } from "@playwright/test";

test.describe("AI Voice Evaluation System E2E", () => {
  test("1. Overview displays KPIs, Elo leaderboard, and charts", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("overview-page")).toBeVisible();
    await expect(page.getByTestId("kpi-top-model")).not.toHaveText("—");
    await expect(page.getByTestId("leaderboard-table").locator("tbody tr")).toHaveCount(4);
    await expect(page.getByText("Multilingual Benchmark Breakdown")).toBeVisible();
  });

  test("2. Blind A/B Arena submits a judgment and updates comparison history", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("nav-arena").click();
    await expect(page.getByTestId("arena-page")).toBeVisible();

    await page.getByTestId("winner-btn-A").click();
    await page.getByTestId("arena-rationale-input").fill("Playwright E2E verified cleaner prosody on Model A.");
    await page.getByTestId("arena-submit-btn").click();

    await expect(page.getByTestId("arena-status-banner")).toBeVisible();
    await expect(page.getByTestId("comparisons-table")).toContainText("Playwright E2E verified cleaner prosody");
  });

  test("3. Datasets inspector filters multilingual samples and computes instant WER/CER", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("nav-datasets").click();
    await expect(page.getByTestId("datasets-page")).toBeVisible();

    await page.getByTestId("lang-filter-fa").click();
    const rows = page.getByTestId("samples-table").locator("tbody tr");
    await expect(rows).toHaveCount(4);

    await page.getByTestId("instant-eval-btn").click();
    await expect(page.getByTestId("instant-eval-result")).toBeVisible();
    await expect(page.getByTestId("instant-eval-result")).toContainText("%");
  });

  test("4. Runs page compares baseline vs candidate and launches a new run", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("nav-runs").click();
    await expect(page.getByTestId("runs-page")).toBeVisible();
    await expect(page.getByTestId("regression-verdict")).toBeVisible();

    await page.getByTestId("new-run-name").fill("E2E Verification Run");
    await page.getByTestId("launch-run-btn").click();
    await expect(page.getByTestId("runs-table")).toContainText("E2E Verification Run");
  });

  test("5. Models registry registers a new multilingual voice model", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("nav-models").click();
    await expect(page.getByTestId("models-page")).toBeVisible();

    const uniqueName = `StudioVoice E2E ${Date.now()}`;
    await page.getByTestId("model-name-input").fill(uniqueName);
    await page.getByTestId("model-provider-input").fill("StudioAudio");
    await page.getByTestId("register-model-btn").click();

    await expect(page.getByTestId("models-page")).toContainText(uniqueName);
  });

  test("6. Export endpoints return valid CSV and JSON payloads", async ({ request }) => {
    const lbCsv = await request.get("http://127.0.0.1:8101/api/export/leaderboard?format=csv");
    expect(lbCsv.status()).toBe(200);
    expect(await lbCsv.text()).toContain("elo_rating,win_rate");

    const runs = await (await request.get("http://127.0.0.1:8101/api/runs")).json();
    const runJson = await request.get(`http://127.0.0.1:8101/api/export/runs/${runs[0].id}?format=json`);
    expect(runJson.status()).toBe(200);
    expect((await runJson.json()).id).toBe(runs[0].id);
  });
});
