import type { Claim } from "./api";
import { DECISION_LABELS, moment, money } from "./format";
import { Markdown } from "./Markdown";

const NO_DECISION = {
  waiting: "The agent has not started this claim.",
  in_progress: "The agent is working on this claim.",
  waiting_for_sign_off: "",
  decided: "",
};

function PaymentLine({ claim }: Readonly<{ claim: Claim }>) {
  if (claim.payment)
    return (
      <p>
        Paid {money(claim.payment.amount)} on {moment(claim.payment.paid_at)}.
      </p>
    );
  if (claim.decision?.decision === "approve") return <p>Not paid yet.</p>;
  return null;
}

export function DecisionPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { decision, sign_off: signOff } = claim;
  return (
    <section className="panel" aria-labelledby="decision">
      <h2 id="decision">Decision</h2>
      {decision ? (
        <>
          <p className="outcome">
            {DECISION_LABELS[decision.decision]}
            {decision.decision === "approve" && (
              <span className="mono"> {money(decision.payout)}</span>
            )}
          </p>
          <p>{decision.reason}</p>
          <details>
            <summary>
              Policy section {decision.policy_section.number}:{" "}
              {decision.policy_section.title}
            </summary>
            <Markdown text={decision.policy_section.text} />
          </details>
          {signOff && (
            <p>
              Signed off by {signOff.handler_name} on{" "}
              {moment(signOff.signed_off_at)}.
            </p>
          )}
          <PaymentLine claim={claim} />
        </>
      ) : (
        <p>{NO_DECISION[claim.status]}</p>
      )}
    </section>
  );
}
