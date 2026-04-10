import { test, expect } from "@playwright/test";

test.describe("Sources UI", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/projects/test-project/sources");
  });

  test("should display sources page", async ({ page }) => {
    await expect(page.getByTestId("sources-page")).toBeVisible();
    await expect(page.getByText("Sources")).toBeVisible();
  });

  test("should show empty state when no sources", async ({ page }) => {
    await expect(page.getByTestId("sources-empty-state")).toBeVisible();
    await expect(page.getByText("No sources uploaded yet")).toBeVisible();
  });

  test("should upload a file", async ({ page }) => {
    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles({
      name: "test-document.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("test pdf content"),
    });
    
    await expect(page.getByTestId("upload-progress")).toBeVisible();
  });

  test("should display source list", async ({ page }) => {
    await expect(page.getByTestId("source-list")).toBeVisible();
  });

  test("should archive a source", async ({ page }) => {
    const archiveButton = page.getByTestId("source-archive-test-source-id");
    await archiveButton.click();
    
    await expect(page.getByText("Source archived")).toBeVisible();
  });
});
