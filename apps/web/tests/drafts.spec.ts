import { test, expect } from "@playwright/test";

test.describe("Drafts UI", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/projects/test-project/drafts");
  });

  test("should display drafts page", async ({ page }) => {
    await expect(page.getByTestId("drafts-page")).toBeVisible();
    await expect(page.getByText("Drafts")).toBeVisible();
  });

  test("should filter drafts by status", async ({ page }) => {
    await page.getByTestId("status-filter").selectOption("pending");
    await expect(page.getByTestId("draft-list")).toBeVisible();
  });

  test("should create a new draft", async ({ page }) => {
    await page.getByText("New Draft").click();
    await expect(page.getByTestId("draft-editor")).toBeVisible();
    
    await page.getByTestId("draft-content").fill("Test draft content");
    await page.getByTestId("save-draft").click();
    
    await expect(page.getByText("Draft saved")).toBeVisible();
  });

  test("should review a draft", async ({ page }) => {
    await page.goto("/projects/test-project/drafts/test-draft-id");
    await expect(page.getByTestId("draft-detail")).toBeVisible();
    
    await page.getByTestId("approve-draft").click();
    await expect(page.getByText("Draft approved")).toBeVisible();
  });
});
