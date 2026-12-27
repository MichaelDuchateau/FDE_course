import type { Step } from "./api";
import { Loading } from "./Loading";
import { Markdown } from "./Markdown";
import { useApi } from "./useApi";

const TOOL_LABELS: Record<string, string> = {
  read_claim: "Read the claim",
  read_policy: "Read the policy",
  read_claim_history: "Read the claim history",
  read_policy_wording: "Read the policy wording",
  record_decision: "Record the decision",
  pay_claim: "Pay the claim",
};

interface Action {
  step: Step;
  result?: string;
}

/** Joins each tool call to its result, which can arrive after other calls. */
function actions(steps: Step[]): Action[] {
  const list: Action[] = [];
  for (const step of steps) {
    if (step.kind === "tool_result") {
      const call = list.find(
        (action) =>
          action.step.kind === "tool_call" &&
          action.step.name === step.name &&
          action.result === undefined,
      );
      if (call) call.result = step.detail;
    } else {
      list.push({ step });
    }
  }
  return list;
}

function pretty(text: string): string {
  return /^[{[]/.test(text) ? JSON.stringify(JSON.parse(text), null, 2) : text;
}

function ActionRow({ action }: Readonly<{ action: Action }>) {
  const { step, result } = action;
  const label = (
    <>
      <span className="mono quiet">
        {new Date(step.created_at).toLocaleTimeString("en-US")}
      </span>{" "}
      {TOOL_LABELS[step.name] ?? step.name}
    </>
  );
  if (step.kind === "message")
    return (
      <li>
        <Markdown text={step.detail} />
      </li>
    );
  if (result === undefined) return <li>{label} (working)</li>;
  return (
    <li>
      <details>
        <summary>{label}</summary>
        <pre>
          {[step.detail, result].filter(Boolean).map(pretty).join("\n\n")}
        </pre>
      </details>
      {result.startsWith("Refused") && <p>{result}</p>}
    </li>
  );
}

export function StepsPanel({ claimId }: Readonly<{ claimId: string }>) {
  const { data: steps, failed } = useApi<Step[]>(`/claims/${claimId}/steps`);
  if (!steps) return <Loading failed={failed} />;

  return (
    <section className="panel" aria-labelledby="steps">
      <h2 id="steps">The agent&rsquo;s steps</h2>
      {steps.length === 0 && <p>No steps yet.</p>}
      <ol className="plain steps">
        {actions(steps).map((action) => (
          <ActionRow key={action.step.step_id} action={action} />
        ))}
      </ol>
    </section>
  );
}
