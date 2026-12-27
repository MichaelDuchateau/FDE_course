import type { Claim } from "./api";
import { DECISION_LABELS, moment, money } from "./format";
import { Markdown } from "./Markdown";
import { PaymentPanel } from "./PaymentPanel";

const NO_DECISION = {
  waiting: "The agent has not started this claim.",
  in_progress: "The agent is working on this claim.",
  waiting_for_sign_off: "",
  decided: "",
};

export function DecisionPanel({
  claim,
  onChange,
}: Readonly<{ claim: Claim; onChange: () => Promise<void> }>) {
  const { decision, sign_off: signOff, payment } = claim;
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
          <Markdown text={decision.reason} />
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
          {payment && (
            <p>
              Paid {money(payment.amount)} on {moment(payment.paid_at)}.
            </p>
          )}
          {decision.decision === "approve" && !payment && (
            <PaymentPanel
              claim={claim}
              payout={decision.payout}
              onChange={onChange}
            />
          )}
        </>
      ) : (
        <p>{NO_DECISION[claim.status]}</p>
      )}
    </section>
  );
}
