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
  const routes: Record<string, unknown> = {
    [URL]: shown,
    [`${URL}/policy`]: policy,
    [`${URL}/history`]: [previous],
    [`${URL}/steps`]: [],
    "/api/handlers": [
      {
        handler_id: "HND-01",
        name: "Dana Whitfield",
        role: "Senior Claims Handler",
        can_approve_over_limit: true,
      },
    ],
  };
  return { routes, fetchStub: open("#/claims/CLM-1001", routes) };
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

describe("sign-off and payment", () => {
  const signedOff: Claim = {
    ...approved,
    status: "decided",
    sign_off: {
      handler_id: "HND-01",
      handler_name: "Dana Whitfield",
      signed_off_at: "2026-07-01T11:00:00+00:00",
    },
  };
  const refusal = "CLM-1001 is already paid.";

  function refused() {
    return Response.json({ detail: refusal }, { status: 409 });
  }

  it("needs a handler, then signs off and pays", async () => {
    const { routes, fetchStub } = openClaim(approved);
    const button = await screen.findByRole<HTMLButtonElement>("button", {
      name: "Sign off and pay $1,150.00",
    });
    expect(button.disabled).toBe(true);
    await screen.findByRole("option", { name: "Dana Whitfield" });
    fireEvent.change(screen.getByLabelText("Handler"), {
      target: { value: "HND-01" },
    });
    routes[`POST ${URL}/sign-off`] = signedOff;
    routes[`POST ${URL}/payment`] = signedOff;
    routes[URL] = {
      ...signedOff,
      payment: { amount: 1150, paid_at: "2026-07-01T11:00:00+00:00" },
    };
    fireEvent.click(button);
    expect(await screen.findByText(/^Paid \$1,150.00/)).toBeDefined();
    expect(screen.queryByRole("button")).toBeNull();
    const posts = fetchStub.mock.calls.filter(([, init]) => init?.method);
    expect(posts.map(([url, init]) => [url, init?.body])).toEqual([
      [`${URL}/sign-off`, '{"handler_id":"HND-01"}'],
      [`${URL}/payment`, '{"amount":1150}'],
    ]);
  });

  it("shows the backend's reason when a payment is refused", async () => {
    const { routes } = openClaim(signedOff);
    routes[`POST ${URL}/payment`] = refused();
    fireEvent.click(
      await screen.findByRole("button", { name: "Pay $1,150.00" }),
    );
    expect((await screen.findByRole("alert")).textContent).toBe(refusal);
  });

  it("does not pay when the sign-off is refused", async () => {
    const { routes, fetchStub } = openClaim(approved);
    routes[`POST ${URL}/sign-off`] = refused();
    await screen.findByRole("option", { name: "Dana Whitfield" });
    fireEvent.change(screen.getByLabelText("Handler"), {
      target: { value: "HND-01" },
    });
    fireEvent.click(screen.getByRole("button"));
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(fetchStub.mock.calls.map(([url]) => url)).not.toContain(
      `${URL}/payment`,
    );
  });
});

describe("the agent's steps", () => {
  function step(id: number, kind: string, name: string, detail: string) {
    return {
      step_id: id,
      thread_id: "thread-1",
      kind,
      name,
      detail,
      created_at: "2026-07-01T10:00:00+00:00",
    };
  }

  it("joins each call to its result", async () => {
    const { routes } = openClaim(claim);
    routes[`${URL}/steps`] = [
      step(1, "tool_call", "read_claim", ""),
      step(2, "tool_call", "read_policy", ""),
      step(3, "tool_result", "read_policy", '{"plan":"premium"}'),
      step(4, "tool_call", "pay_claim", '{"amount":1150}'),
      step(5, "tool_result", "pay_claim", "Refused: It needs a sign-off."),
      step(6, "message", "agent", "The payment waits."),
    ];
    const heading = await screen.findByRole("heading", { name: /steps/ });
    const panel = within(heading.closest("section") ?? document.body);
    await panel.findByText("The payment waits.", undefined, { timeout: 4000 });
    const [reading, policyRow, payment] = panel.getAllByRole("listitem");
    expect(reading.textContent).toContain("Read the claim (working)");
    expect(policyRow.querySelector("pre")?.textContent).toBe(
      '{\n  "plan": "premium"\n}',
    );
    expect(
      within(payment).getByText("Refused: It needs a sign-off."),
    ).toBeDefined();
  });
});

it("shows the higher limit that Electronics Plus gives", async () => {
  open("#/claims/CLM-1001", {
    [URL]: claim,
    [`${URL}/history`]: [],
    [`${URL}/steps`]: [],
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
