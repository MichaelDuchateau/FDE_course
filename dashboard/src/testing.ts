import { vi } from "vitest";
import type { Claim, ClaimSummary, Policy } from "./api";

export const summary: ClaimSummary = {
  claim_id: "CLM-1001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  summary: "Flight canceled",
  submitted_on: "2026-06-24",
  amount_claimed: 1250,
  status: "waiting",
  decision: null,
  payout: null,
  paid: false,
};

export const claim: Claim = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight canceled",
  story: "My flight home was canceled.",
  items: [{ description: "Hotel", category: "accommodation", amount: 1250 }],
  amount_claimed: 1250,
  documents: [
    { name: "Hotel receipt", type: "receipt", content: "Total paid: $1250." },
  ],
  status: "waiting",
  decision: null,
  sign_off: null,
  payment: null,
};

export const approved: Claim = {
  ...claim,
  status: "waiting_for_sign_off",
  decision: {
    decision: "approve",
    payout: 1150,
    reason: "The delay is covered.",
    policy_section: {
      number: 3,
      title: "Trip Delay",
      text: "We pay **delays**.",
    },
    decided_at: "2026-07-01T10:00:00+00:00",
  },
};

export const policy: Policy = {
  policy_id: "POL-2001",
  status: "active",
  purchased_on: "2026-04-22",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  plan: {
    name: "UnderCover Premium",
    trip_cancellation_max: 5000,
    trip_delay_waiting_hours: 6,
    trip_delay_max: 800,
    baggage_delay_waiting_hours: 12,
    baggage_delay_max: 300,
    baggage_max: 1500,
    per_item_limit: 300,
    passport_max: 250,
    emergency_medical_max: 100000,
    deductible: 50,
  },
  add_ons: [],
};

/** Answers the dashboard's requests from a table of paths, which a test can change. */
export function stubApi(routes: Record<string, unknown>) {
  const fetchStub = vi.fn((url: string, init?: RequestInit) => {
    const key = init?.method ? `${init.method} ${url}` : url;
    if (!(key in routes)) return Promise.reject(new Error(`no route ${key}`));
    const body = routes[key];
    return Promise.resolve(
      body instanceof Response ? body.clone() : Response.json(body),
    );
  });
  vi.stubGlobal("fetch", fetchStub);
  return fetchStub;
}
