import { useState } from "react";
import { type Claim, type Handler, post } from "./api";
import { money } from "./format";
import { useApi } from "./useApi";

function HandlerChoice({
  value,
  onChange,
}: Readonly<{ value: string; onChange: (handlerId: string) => void }>) {
  const { data: handlers } = useApi<Handler[]>("/handlers");
  return (
    <label>
      Handler{" "}
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        <option value="">Choose your name</option>
        {handlers
          ?.filter((handler) => handler.can_approve_over_limit)
          .map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
      </select>
    </label>
  );
}

/** Signs off an approved payout if it needs that, then pays it. */
export function PaymentPanel({
  claim,
  payout,
  onChange,
}: Readonly<{ claim: Claim; payout: number; onChange: () => Promise<void> }>) {
  const [handlerId, setHandlerId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const needsSignOff = claim.status === "waiting_for_sign_off";
  const path = `/claims/${claim.claim_id}`;

  async function pay() {
    setBusy(true);
    setError("");
    try {
      if (needsSignOff)
        await post(`${path}/sign-off`, { handler_id: handlerId });
      await post(`${path}/payment`, { amount: payout });
    } catch (reason) {
      setError((reason as Error).message);
    }
    await onChange();
    setBusy(false);
  }

  return (
    <div className="payment">
      <p>
        {needsSignOff
          ? "This payout is over the limit, so it needs a handler\u2019s sign-off before payment."
          : "This payout is approved and not paid yet."}
      </p>
      {needsSignOff && (
        <HandlerChoice value={handlerId} onChange={setHandlerId} />
      )}
      <button
        type="button"
        disabled={busy || (needsSignOff && !handlerId)}
        onClick={() => void pay()}
      >
        {needsSignOff ? "Sign off and pay" : "Pay"} {money(payout)}
      </button>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
