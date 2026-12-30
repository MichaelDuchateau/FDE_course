import type { PreviousClaim } from "./api";
import { day, money, words } from "./format";
import { Loading } from "./Loading";
import { useApi } from "./useApi";

export function HistoryPanel({ claimId }: Readonly<{ claimId: string }>) {
  const { data: history, failed } = useApi<PreviousClaim[]>(
    `/claims/${claimId}/history`,
  );
  if (!history) return <Loading failed={failed} />;

  return (
    <section className="panel" aria-labelledby="history">
      <h2 id="history">Claim history</h2>
      {history.length === 0 && <p>No earlier claims.</p>}
      <ul className="plain">
        {history.map((claim) => (
          <li key={claim.claim_id}>
            <strong>{claim.summary}</strong>
            <div className="quiet">
              <span className="mono">{claim.claim_id}</span>, filed{" "}
              {day(claim.filed_on)}. {words(claim.outcome)},{" "}
              {money(claim.amount_paid)} paid.
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
