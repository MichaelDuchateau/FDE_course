export type Status =
  "waiting" | "in_progress" | "waiting_for_sign_off" | "decided";
export type DecisionType = "approve" | "decline" | "refer";

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  summary: string;
  submitted_on: string;
  amount_claimed: number;
  status: Status;
  decision: DecisionType | null;
  payout: number | null;
  paid: boolean;
}

export interface Decision {
  decision: DecisionType;
  payout: number;
  reason: string;
  policy_section: { number: number; title: string; text: string };
  decided_at: string;
}

export interface Claim {
  claim_id: string;
  policy_id: string;
  customer_name: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  incident_location: string;
  summary: string;
  story: string;
  items: { description: string; category: string; amount: number }[];
  amount_claimed: number;
  documents: { name: string; type: string; content: string }[];
  status: Status;
  decision: Decision | null;
  sign_off: {
    handler_id: string;
    handler_name: string;
    signed_off_at: string;
  } | null;
  payment: { amount: number; paid_at: string } | null;
}

export interface Policy {
  policy_id: string;
  status: string;
  purchased_on: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
  plan: {
    name: string;
    trip_cancellation_max: number;
    trip_delay_waiting_hours: number;
    trip_delay_max: number;
    baggage_delay_waiting_hours: number;
    baggage_delay_max: number;
    baggage_max: number;
    per_item_limit: number;
    passport_max: number;
    emergency_medical_max: number;
    deductible: number;
  };
  add_ons: {
    name: string;
    effect: string;
    electronics_per_item_limit: number | null;
  }[];
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  incident_date: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface Step {
  step_id: number;
  thread_id: string;
  kind: "message" | "tool_call" | "tool_result";
  name: string;
  detail: string;
  created_at: string;
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) {
    const { detail } = (await response.json()) as { detail: string };
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function get<T>(path: string): Promise<T> {
  return request<T>(path);
}

export function post(path: string, body: object): Promise<Claim> {
  return request<Claim>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
