import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Claim } from "./api";
import { approved, claim, policy, stubApi, summary } from "./testing";

const URL = "/api/claims/CLM-1001";
const previous = {
  claim_id: "CLM-0412",
  filed_on: "2024-08-19",
  incident_date: "2024-08-09",
  claim_type: "baggage_delay",
  summary: "Bag arrived late",
  outcome: "approved",
  amount_paid: 140,
};

function open(hash: string, routes: Record<string, unknown>) {
  window.location.hash = hash;
  const fetchStub = stubApi(routes);
  render(<App />);
  return fetchStub;
}

function openClaim(shown: Claim) {
  open("#/claims/CLM-1001", {
    [URL]: shown,
    [`${URL}/policy`]: policy,
    [`${URL}/history`]: [previous],
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("the queue", () => {
  it("shows each claim and the number in each state", async () => {
    open("", {
      "/api/claims": [
        summary,
        {
          ...summary,
          claim_id: "CLM-1002",
          status: "decided",
          decision: "approve",
          payout: 420,
          paid: true,
        },
      ],
    });
    const row = (await screen.findByText("CLM-1002")).closest("tr");
    expect(row?.textContent).toContain("$1,250.00");
    expect(row?.textContent).toContain("DecidedApprove$420.00Paid");
    const counts = within(screen.getByRole("list")).getAllByRole("listitem");
    expect(counts.map((count) => count.textContent)).toEqual([
      "1Waiting",
      "0In progress",
      "0Waiting for sign-off",
      "1Decided",
    ]);
  });

  it("says when the backend is down", async () => {
    open("", {});
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("not responding");
  });
});

describe("a claim", () => {
  it("shows the claim, its policy and its history", async () => {
    openClaim(claim);
    expect(
      await screen.findByText("My flight home was canceled."),
    ).toBeDefined();
    expect(
      screen.getByText("The agent has not started this claim."),
    ).toBeDefined();
    expect(screen.getByText("Total paid: $1250.")).toBeDefined();
    expect(await screen.findByText("UnderCover Premium")).toBeDefined();
    expect(screen.getByText("6 hours")).toBeDefined();
    expect(await screen.findByText("Bag arrived late")).toBeDefined();
  });

  it("shows the decision, its reason and the policy section", async () => {
    openClaim(approved);
    expect(await screen.findByText("The delay is covered.")).toBeDefined();
    expect(screen.getByText("$1,150.00")).toBeDefined();
    expect(screen.getByText("Policy section 3: Trip Delay")).toBeDefined();
    expect(screen.getByText("Not paid yet.")).toBeDefined();
  });

  it("shows the sign-off and the payment", async () => {
    openClaim({
      ...approved,
      status: "decided",
      sign_off: {
        handler_id: "HND-01",
        handler_name: "Dana Whitfield",
        signed_off_at: "2026-07-01T11:00:00+00:00",
      },
      payment: { amount: 1150, paid_at: "2026-07-01T11:00:00+00:00" },
    });
    expect(
      await screen.findByText(/Signed off by Dana Whitfield/),
    ).toBeDefined();
    expect(screen.getByText(/^Paid \$1,150.00/)).toBeDefined();
  });

  it.each([
    ["baggage", "Per-item limit$300.00"],
    ["baggage_delay", "Waiting period12 hours"],
    ["emergency_medical", "Maximum$100,000.00"],
    ["passport", "Maximum$250.00"],
    ["trip_cancellation", "Maximum$5,000.00"],
  ])("shows the plan's limits for %s", async (type, limit) => {
    openClaim({ ...claim, claim_type: type });
    const heading = await screen.findByRole("heading", { name: "Policy" });
    expect(heading.parentElement?.textContent).toContain(limit);
  });
});

it("shows the higher limit that Electronics Plus gives", async () => {
  open("#/claims/CLM-1001", {
    [URL]: claim,
    [`${URL}/history`]: [],
    [`${URL}/policy`]: {
      ...policy,
      add_ons: [
        {
          name: "Electronics Plus",
          effect: "Raises the limit.",
          electronics_per_item_limit: 1200,
        },
      ],
    },
  });
  expect(await screen.findByText("Electronics Plus")).toBeDefined();
  expect(screen.getByText("$1,200.00")).toBeDefined();
  expect(await screen.findByText("No earlier claims.")).toBeDefined();
});

describe("the agent page", () => {
  it("shows the instructions and nothing to edit", async () => {
    open("#/agent", {
      "/api/instructions": {
        text: "## Decisions\n\n- **Approve** covered claims\n- Refer the rest\n\n1. Read\n2. Decide",
      },
    });
    expect(
      await screen.findByRole("heading", { name: "Decisions" }),
    ).toBeDefined();
    expect(screen.getByText("Approve").tagName).toBe("STRONG");
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("is one click from the queue", async () => {
    open("", {
      "/api/claims": [summary],
      "/api/instructions": { text: "Work the claims." },
    });
    fireEvent.click(await screen.findByRole("link", { name: "Agent" }));
    expect(await screen.findByText("Work the claims.")).toBeDefined();
  });
});
