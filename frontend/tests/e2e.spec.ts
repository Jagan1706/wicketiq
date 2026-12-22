import { expect, test } from "@playwright/test";

test.describe("WicketIQ End-to-End Suite", () => {
  test("renders live scoreboard, tabs, and connects WebSocket", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("WICKETIQ")).toBeVisible();
    await expect(page.getByLabel("Live match scoreboard")).toBeVisible();
    await expect(page.getByText("LIVE", { exact: true })).toBeVisible({ timeout: 10000 });

    // Keyboard & tab navigation across all modules
    for (const tabName of [
      "Intelligence",
      "Predict & ML",
      "FanVerse",
      "CricketGPT",
      "Moments",
      "Live Feed",
    ]) {
      await page.getByRole("tab", { name: tabName }).click();
    }
  });

  test("CricketGPT answers match question and refuses off-topic", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("tab", { name: "CricketGPT" }).click();

    const input = page.getByLabel("Ask CricketGPT a question");
    await input.fill("What is the current score and run rate?");
    await page.getByLabel("Submit question").click();
    await expect(page.getByText(/Q: What is the current score/i)).toBeVisible({ timeout: 10000 });

    await input.fill("What is the weather tomorrow?");
    await page.getByLabel("Submit question").click();
    await expect(page.getByText(/cannot answer/i)).toBeVisible({ timeout: 10000 });
  });

  test("Auth modal opens and signs in admin", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Sign In/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();

    await page.getByLabel("Email").fill("admin@wicketiq.ai");
    await page.getByLabel("Password").fill("admin123");
    await page.getByRole("button", { name: "Sign In", exact: true }).click();

    await expect(page.getByText("WicketIQ Admin")).toBeVisible({ timeout: 10000 });
  });
});
