import type { Claim } from "./api";
import { DecisionPanel } from "./DecisionPanel";
import { day, money, words } from "./format";
import { HistoryPanel } from "./HistoryPanel";
import { Loading } from "./Loading";
import { PolicyPanel } from "./PolicyPanel";
import { StepsPanel } from "./StepsPanel";
import { StatusBadge } from "./StatusBadge";
import { useApi } from "./useApi";

function StoryPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-labelledby="story">
      <h2 id="story">The customer&rsquo;s story</h2>
      <blockquote>{claim.story}</blockquote>
      <p className="quiet">
        Incident on {day(claim.incident_date)} in {claim.incident_location}.
        Submitted {day(claim.submitted_on)}.
      </p>
    </section>
  );
}

function ItemsPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-labelledby="items">
      <h2 id="items">Items claimed</h2>
      <table>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td className="quiet">{words(item.category)}</td>
              <td className="mono number">{money(item.amount)}</td>
            </tr>
          ))}
          <tr className="total">
            <td colSpan={2}>Total</td>
            <td className="mono number">{money(claim.amount_claimed)}</td>
          </tr>
        </tbody>
      </table>
    </section>
  );
}

function DocumentsPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-labelledby="documents">
      <h2 id="documents">Documents</h2>
      {claim.documents.map((document) => (
        <article key={document.name}>
          <h3>{document.name}</h3>
          <p>{document.content}</p>
        </article>
      ))}
    </section>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const { data: claim, failed, refresh } = useApi<Claim>(`/claims/${claimId}`);

  return (
    <>
      <a href="#/">Back to the queue</a>
      {(failed || !claim) && <Loading failed={failed} />}
      {claim && (
        <>
          <header className="title">
            <div>
              <h1>{claim.summary}</h1>
              <p>
                <span className="mono">{claim.claim_id}</span>,{" "}
                {claim.customer_name}, {words(claim.claim_type).toLowerCase()}
              </p>
            </div>
            <StatusBadge status={claim.status} />
          </header>
          <div className="columns">
            <div>
              <DecisionPanel claim={claim} onChange={refresh} />
              <StepsPanel claimId={claimId} />
              <StoryPanel claim={claim} />
              <ItemsPanel claim={claim} />
              <DocumentsPanel claim={claim} />
            </div>
            <div>
              <PolicyPanel claim={claim} />
              <HistoryPanel claimId={claimId} />
            </div>
          </div>
        </>
      )}
    </>
  );
}
