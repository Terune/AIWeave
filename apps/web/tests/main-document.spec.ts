import { test, expect } from "@playwright/test";

test.describe("Main Document UI", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/projects/test-project/main-document");
  });

  test("should display main document page", async ({ page }) => {
    await expect(page.getByTestId("main-document-page")).toBeVisible();
    await expect(page.getByText("Main Document")).toBeVisible();
  });

  test("should show all sections in tabs", async ({ page }) => {
    await expect(page.getByTestId("section-tab-overview")).toBeVisible();
    await expect(page.getByTestId("section-tab-background")).toBeVisible();
    await expect(page.getByTestId("section-tab-key-findings")).toBeVisible();
    await expect(page.getByTestId("section-tab-ideas-discussion")).toBeVisible();
    await expect(page.getByTestId("section-tab-conclusion")).toBeVisible();
  });

  test("should switch between sections", async ({ page }) => {
    await page.getByTestId("section-tab-background").click();
    await expect(page.getByTestId("section-content-background")).toBeVisible();
  });

  test("should show version history", async ({ page }) => {
    await expect(page.getByTestId("version-history")).toBeVisible();
  });

  test("should link to edit section", async ({ page }) => {
    await page.getByText("Edit Section").click();
    await expect(page.url()).toContain("/drafts/new");
  });
});
