import { type APIRequestContext, expect, test } from "@playwright/test";

const BACKEND_URL = "http://127.0.0.1:8001";

/** Sends the backend the requests that the agent makes as it works a claim. */
function agent(request: APIRequestContext, claimId: string) {
  return async (path: string, data: object) => {
    const url = `${BACKEND_URL}/api/claims/${claimId}/${path}`;
    const response = await request.post(url, { data });
    expect(response.ok()).toBe(true);
  };
}

test("the page follows the agent as it works", async ({ page, request }) => {
  const send = agent(request, "CLM-1004");
  await page.goto("/#/claims/CLM-1004");
  await expect(page.getByText("No steps yet.")).toBeVisible();
  await page.evaluate(() => {
    document.body.dataset.loaded = "once";
  });

  await send("start", { thread_id: "e2e" });
  await send("steps", { kind: "tool_call", name: "read_claim", detail: "" });
  await expect(page.getByText("In progress")).toBeVisible();
  await expect(page.getByText("Read the claim")).toBeVisible();

  await send("decision", {
    decision: "approve",
    payout: 186,
    reason: "The bag was late.",
    policy_section: 4,
  });
  await send("payment", { amount: 186 });
  await expect(page.getByText("The bag was late.")).toBeVisible();
  await expect(page.getByText("Paid $186.00")).toBeVisible();
  await expect(page.locator("body")).toHaveAttribute("data-loaded", "once");
});

test("a handler signs off a payout over $1,000", async ({ page, request }) => {
  const send = agent(request, "CLM-1011");
  await send("start", { thread_id: "e2e" });
  await send("decision", {
    decision: "approve",
    payout: 1150,
    reason: "The theft is covered.",
    policy_section: 5,
  });

  await page.goto("/");
  const row = page.getByRole("row", { name: "CLM-1011" });
  await expect(row).toContainText("Waiting for sign-off");
  await expect(row).toContainText("Not paid");
  await row.getByRole("link").click();

  const button = page.getByRole("button", {
    name: "Sign off and pay $1,150.00",
  });
  await expect(button).toBeDisabled();
  await page.getByLabel("Handler").selectOption("Priya Raman");
  await button.click();
  await expect(page.getByText("Signed off by Priya Raman")).toBeVisible();
  await expect(page.getByText("Paid $1,150.00")).toBeVisible();
  await expect(page.getByText("Decided")).toBeVisible();
});
