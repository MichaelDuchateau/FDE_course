import type { ClaimSummary, Status } from "./api";
import { DECISION_LABELS, day, money, STATUS_LABELS, words } from "./format";
import { Loading } from "./Loading";
import { StatusBadge } from "./StatusBadge";
import { useApi } from "./useApi";

const STATUSES = Object.keys(STATUS_LABELS) as Status[];

function payment(claim: ClaimSummary): string {
  if (claim.decision !== "approve") return "";
  return claim.paid ? "Paid" : "Not paid";
}

function Row({ claim }: Readonly<{ claim: ClaimSummary }>) {
  return (
    <tr>
      <td className="mono">
        <a href={`#/claims/${claim.claim_id}`}>{claim.claim_id}</a>
      </td>
      <td>{claim.customer_name}</td>
      <td>
        {words(claim.claim_type)}
        <div className="quiet">{claim.summary}</div>
      </td>
      <td className="date">{day(claim.submitted_on)}</td>
      <td className="mono number">{money(claim.amount_claimed)}</td>
      <td>
        <StatusBadge status={claim.status} />
      </td>
      <td>{claim.decision && DECISION_LABELS[claim.decision]}</td>
      <td className="mono number">
        {claim.decision === "approve" && money(claim.payout ?? 0)}
      </td>
      <td>{payment(claim)}</td>
    </tr>
  );
}

export function QueuePage() {
  const { data: claims, failed } = useApi<ClaimSummary[]>("/claims");

  return (
    <>
      <h1>Claims queue</h1>
      {(failed || !claims) && <Loading failed={failed} />}
      {claims && (
        <>
          <ul className="counts">
            {STATUSES.map((status) => (
              <li key={status} className="panel">
                <span className="count">
                  {claims.filter((claim) => claim.status === status).length}
                </span>
                <StatusBadge status={status} />
              </li>
            ))}
          </ul>
          <div className="panel table">
            <table>
              <thead>
                <tr>
                  <th>Claim</th>
                  <th>Customer</th>
                  <th>Type</th>
                  <th>Submitted</th>
                  <th className="number">Claimed</th>
                  <th>State</th>
                  <th>Decision</th>
                  <th className="number">Payout</th>
                  <th>Payment</th>
                </tr>
              </thead>
              <tbody>
                {claims.map((claim) => (
                  <Row key={claim.claim_id} claim={claim} />
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
