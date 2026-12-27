import type { Claim, Policy } from "./api";
import { day, money } from "./format";
import { Loading } from "./Loading";
import { useApi } from "./useApi";

type Fact = [label: string, value: string];

/** Lists the plan's limits that bear on this type of claim. */
function limits(plan: Policy["plan"], claimType: string): Fact[] {
  const deductible: Fact = ["Deductible", money(plan.deductible)];
  switch (claimType) {
    case "trip_delay":
      return [
        ["Waiting period", `${String(plan.trip_delay_waiting_hours)} hours`],
        ["Maximum", money(plan.trip_delay_max)],
      ];
    case "baggage_delay":
      return [
        ["Waiting period", `${String(plan.baggage_delay_waiting_hours)} hours`],
        ["Maximum", money(plan.baggage_delay_max)],
      ];
    case "baggage":
      return [
        ["Maximum", money(plan.baggage_max)],
        ["Per-item limit", money(plan.per_item_limit)],
        deductible,
      ];
    case "passport":
      return [["Maximum", money(plan.passport_max)]];
    case "emergency_medical":
      return [["Maximum", money(plan.emergency_medical_max)], deductible];
    default:
      return [["Maximum", money(plan.trip_cancellation_max)]];
  }
}

export function PolicyPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { data: policy, failed } = useApi<Policy>(
    `/claims/${claim.claim_id}/policy`,
  );
  if (!policy) return <Loading failed={failed} />;

  const { trip } = policy;
  const facts: Fact[] = [
    ["Policy", policy.policy_id],
    ["Plan", policy.plan.name],
    ["Bought", day(policy.purchased_on)],
    ["Trip", trip.destination],
    ["Dates", `${day(trip.departs_on)} to ${day(trip.returns_on)}`],
    ["Trip cost", money(trip.trip_cost)],
    ["Travelers", policy.travelers.join(", ")],
    ...limits(policy.plan, claim.claim_type),
    ["Add-ons", policy.add_ons.map((addOn) => addOn.name).join(", ") || "None"],
    ...policy.add_ons.flatMap(
      ({ electronics_per_item_limit: limit }): Fact[] =>
        limit === null ? [] : [["Electronics limit", money(limit)]],
    ),
  ];
  return (
    <section className="panel" aria-labelledby="policy">
      <h2 id="policy">Policy</h2>
      <dl>
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className={/\d/.test(value) ? "mono" : undefined}>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
