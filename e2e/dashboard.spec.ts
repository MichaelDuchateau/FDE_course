import { expect, test } from "@playwright/test";

test("a handler opens a claim from the queue", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("row")).toHaveCount(26);
  await page.getByRole("link", { name: "CLM-1001" }).click();
  await expect(
    page.getByRole("heading", { name: "Flight home canceled by the airline" }),
  ).toBeVisible();
  await expect(page.getByText("Hotel Aurelia Fiumicino")).toBeVisible();
  await expect(page.getByText("UnderCover Premium")).toBeVisible();
  await page.getByRole("link", { name: "Back to the queue" }).click();
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
});

test("the agent's instructions are read only", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Agent" }).click();
  await expect(
    page.getByRole("heading", { name: "Agent instructions" }),
  ).toBeVisible();
  await expect(
    page.getByText("You are the UnderCover Agent.", { exact: false }),
  ).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("button")).toHaveCount(0);
});
