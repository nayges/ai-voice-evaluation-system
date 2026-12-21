import { expect, test } from "@playwright/test";
import path from "path";

const OUT = path.resolve(__dirname, "../../docs/screenshots");

test("capture portfolio screenshots", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto("/");
  await expect(page.getByTestId("overview-page")).toBeVisible();
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT, "01-overview-leaderboard.png"), fullPage: true });

  await page.getByTestId("nav-arena").click();
  await expect(page.getByTestId("arena-page")).toBeVisible();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, "02-blind-ab-arena.png"), fullPage: true });

  await page.getByTestId("nav-datasets").click();
  await expect(page.getByTestId("datasets-page")).toBeVisible();
  await page.getByTestId("instant-eval-btn").click();
  await expect(page.getByTestId("instant-eval-result")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(OUT, "03-datasets-inspector.png"), fullPage: true });

  await page.getByTestId("nav-runs").click();
  await expect(page.getByTestId("runs-page")).toBeVisible();
  await expect(page.getByTestId("regression-verdict")).toBeVisible();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, "04-runs-regression-diff.png"), fullPage: true });

  await page.getByTestId("nav-models").click();
  await expect(page.getByTestId("models-page")).toBeVisible();
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(OUT, "05-models-registry.png"), fullPage: true });
});
