"""The tools the agent uses to work one claim."""

from typing import Literal

import httpx
from langchain_core.tools import BaseTool, tool

from agent.client import refusal


def claim_tools(client: httpx.Client, claim_id: str) -> list[BaseTool]:
    """Return tools that can read, decide and pay only the given claim."""
    claim_url = f"/api/claims/{claim_id}"

    def read(url: str) -> str:
        response = client.get(url)
        return refusal(response) or response.text

    @tool
    def read_claim() -> str:
        """Read the claim: the customer's story, the items and the documents."""
        return read(claim_url)

    @tool
    def read_policy() -> str:
        """Read the customer's policy: trip, travelers, plan limits and add-ons."""
        return read(f"{claim_url}/policy")

    @tool
    def read_claim_history() -> str:
        """Read the customer's earlier claims."""
        return read(f"{claim_url}/history")

    @tool
    def read_policy_wording() -> str:
        """Read the policy wording, which every decision follows."""
        response = client.get("/api/policy-wording")
        return refusal(response) or response.json()["text"]

    @tool
    def record_decision(
        decision: Literal["approve", "decline", "refer"],
        payout: float,
        reason: str,
        policy_section: int,
    ) -> str:
        """Record the decision on the claim. This can be done only once.

        Args:
            decision: Approve, decline or refer.
            payout: The payout in US dollars, or 0 to decline or refer.
            reason: Two or three sentences that explain the decision.
            policy_section: The number of the section of the policy wording, 1 to 12.
        """
        response = client.post(
            f"{claim_url}/decision",
            json={
                "decision": decision,
                "payout": payout,
                "reason": reason,
                "policy_section": policy_section,
            },
        )
        if refused := refusal(response):
            return refused
        if response.json()["status"] == "waiting_for_sign_off":
            return "Recorded. The payment waits for a handler's sign-off."
        return "Recorded."

    @tool
    def pay_claim(amount: float) -> str:
        """Pay the approved payout on the claim.

        Args:
            amount: The approved payout in US dollars.
        """
        response = client.post(f"{claim_url}/payment", json={"amount": amount})
        return refusal(response) or f"Paid ${amount:,.2f}."

    return [
        read_claim,
        read_policy,
        read_claim_history,
        read_policy_wording,
        record_decision,
        pay_claim,
    ]
