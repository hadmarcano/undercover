import { expect, test, type APIRequestContext } from "@playwright/test";

async function decide(
  request: APIRequestContext,
  claimId: string,
  payout: number,
) {
  await request.post(`/api/claims/${claimId}/start`);
  await request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision: "approve",
      payout,
      reasons: "Covered by the policy wording.",
      policy_section: "5. Baggage and Personal Effects",
    },
  });
}

test("the queue lists every claim in order", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
  const rows = page.locator("tbody tr");
  await expect(rows).toHaveCount(25);
  await expect(rows.first()).toContainText("CLM-1001");
  await expect(rows.last()).toContainText("CLM-1025");
});

test("a claim page shows the claim in full", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1002" }).click();
  await expect(
    page.getByText("Suitcase lost on a connecting flight"),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Items claimed" }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "Hard-shell suitcase" }),
  ).toBeVisible();
  await expect(page.getByText("UnderCover Premium")).toBeVisible();
  await expect(
    page.getByText("The agent has not decided this claim yet."),
  ).toBeVisible();
});

test("a decided claim shows its decision, payment and the agent's steps", async ({
  page,
  request,
}) => {
  await decide(request, "CLM-1006", 300);
  await request.post("/api/claims/CLM-1006/steps", {
    data: { kind: "tool_call", content: 'get_claim({"claim_id": "CLM-1006"})' },
  });
  await request.post("/api/claims/CLM-1006/payment", { data: { amount: 300 } });
  await page.goto("/#/claims/CLM-1006");
  await expect(page.getByText("Covered by the policy wording.")).toBeVisible();
  await expect(page.getByText("Paid $300.00.")).toBeVisible();
  await expect(
    page.getByText('get_claim({"claim_id": "CLM-1006"})'),
  ).toBeVisible();
});

test("a handler signs off a payout over $1,000", async ({ page, request }) => {
  await decide(request, "CLM-1005", 1500);
  const refused = await request.post("/api/claims/CLM-1005/payment", {
    data: { amount: 1500 },
  });
  expect(refused.status()).toBe(409);

  await page.goto("/#/claims/CLM-1005");
  await expect(page.getByText("Held until a handler signs off.")).toBeVisible();
  await page.getByLabel("Handler").selectOption({ label: "Dana Whitfield" });
  await page.getByRole("button", { name: "Sign off and pay" }).click();
  await expect(
    page.getByText("Paid $1,500.00 after sign-off by Dana Whitfield."),
  ).toBeVisible();
});

test("the agent's instructions are shown read only", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(page.getByText("You are the UnderCover Agent.")).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
});
