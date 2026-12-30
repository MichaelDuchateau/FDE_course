"""Runs the agent: `uv run -m agent` for the queue, or add a claim id for one claim."""

import sys
from uuid import uuid4

from agent.client import backend
from agent.main import run


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims in queue order."""
    with backend() as client:
        claims = client.get("/api/claims").raise_for_status().json()
    return [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]


def outcome(claim_id: str) -> str | None:
    """Return the decision on a claim in a few words, or None without a decision."""
    with backend() as client:
        claim = client.get(f"/api/claims/{claim_id}").raise_for_status().json()
    if claim["decision"] is None:
        return None
    decision = claim["decision"]
    if decision["decision"] != "approve":
        return decision["decision"]
    if claim["payment"]:
        payment = "paid"
    elif claim["status"] == "waiting_for_sign_off":
        payment = "waiting for sign-off"
    else:
        payment = "not paid"
    return f"approve ${decision['payout']:,.2f}, {payment}"


def work_claims(claim_ids: list[str]) -> int:
    """Work the claims in turn and return how many ended without a decision."""
    failures = 0
    for claim_id in claim_ids:
        print(f"{claim_id}: ", end="", flush=True)
        try:
            run(claim_id, str(uuid4()))
            result = outcome(claim_id)
        except Exception as error:  # one failed claim must not stop the queue
            print(f"failed. {error}")
            failures += 1
            continue
        print(result or "no decision, so it is waiting again")
        failures += result is None
    return failures


def main() -> None:
    """Work the claim named on the command line, or every waiting claim."""
    if work_claims(sys.argv[1:] or waiting_claims()):
        sys.exit(1)


if __name__ == "__main__":
    main()
