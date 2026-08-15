import { expect, test } from "@playwright/test";

import { mockLangGraphAPI } from "./utils/mock-api";

test.describe("Root route", () => {
  test("redirects to the chat page when authenticated", async ({ page }) => {
    mockLangGraphAPI(page);

    await page.goto("/");

    // The e2e web server runs with DEER_FLOW_AUTH_DISABLED=1, so the root
    // route treats the visitor as authenticated and lands on a new chat.
    await page.waitForURL("**/workspace/chats/new");
    await expect(page).toHaveURL(/\/workspace\/chats\/new/);
  });
});
