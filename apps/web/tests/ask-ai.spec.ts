import { test, expect } from "@playwright/test";

const PROJECT_ID = "test-project-1";

test.describe("Ask AI", () => {
  test.beforeEach(async ({ page }) => {
    await page.route("**/api/auth/session", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user: { id: "user-1", email: "test@example.com", name: "Test" },
        }),
      }),
    );

    await page.route("**/api/v1/projects/*/ai-settings", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ top_k: 5, score_threshold: 0.5, model: "default" }),
      }),
    );
  });

  test("asking a question shows the answer", async ({ page }) => {
    await page.route("**/api/v1/projects/*/ask-ai", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          answer: "Based on the sources, the answer is 42.",
          citations: [],
        }),
      }),
    );

    await page.goto(`/projects/${PROJECT_ID}/ask-ai`);

    const input = page.getByTestId("chat-input");
    await input.fill("What is the answer?");
    await page.getByTestId("chat-send-button").click();

    await expect(page.getByTestId("chat-message-user")).toContainText(
      "What is the answer?",
    );
    await expect(page.getByTestId("chat-message-assistant")).toContainText(
      "answer is 42",
    );
  });

  test("citations appear with the response", async ({ page }) => {
    await page.route("**/api/v1/projects/*/ask-ai", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          answer: "See the referenced document.",
          citations: [
            {
              source_id: "s1",
              chunk_id: "c1",
              excerpt: "The relevant excerpt from the source.",
              source_title: "Research Paper A",
            },
          ],
        }),
      }),
    );

    await page.goto(`/projects/${PROJECT_ID}/ask-ai`);

    await page.getByTestId("chat-input").fill("Show me sources");
    await page.getByTestId("chat-send-button").click();

    await expect(page.getByTestId("chat-citations")).toBeVisible();
    await expect(page.getByTestId("citation-card").first()).toContainText(
      "Research Paper A",
    );
  });

  test("settings update persists", async ({ page }) => {
    let savedSettings = { top_k: 5, score_threshold: 0.5, model: "default" };

    await page.route("**/api/v1/projects/*/ai-settings", (route) => {
      if (route.request().method() === "PUT") {
        savedSettings = { ...savedSettings, ...route.request().postDataJSON() };
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(savedSettings),
        });
      }
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(savedSettings),
      });
    });

    await page.goto(`/projects/${PROJECT_ID}/ask-ai`);

    await page.getByTestId("ai-settings-toggle").click();
    await page.getByTestId("ai-setting-top-k").fill("10");
    await page.getByTestId("ai-setting-top-k").blur();

    expect(savedSettings.top_k).toBe(10);
  });
});
