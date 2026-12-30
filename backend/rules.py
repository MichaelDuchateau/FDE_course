"""The operations that change a claim, with the rules they enforce."""

from datetime import UTC, datetime

from fastapi import HTTPException

from backend import store
from backend.models import DecisionInput, Step, StepInput
from backend.store import Connection


def now() -> str:
    """Return the current time in UTC."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def refuse(reason: str) -> HTTPException:
    """Return the error for an operation that the claim's state doesn't allow."""
    return HTTPException(409, reason)


def set_status(connection: Connection, claim_id: str, status: str) -> None:
    """Move a claim to another state."""
    connection.execute(
        "UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id)
    )


def approval_limit(connection: Connection) -> float:
    """Return the largest payout that needs no sign-off."""
    row = connection.execute("SELECT payout_approval_limit FROM company").fetchone()
    return row["payout_approval_limit"]


def start(connection: Connection, claim_id: str, thread_id: str) -> None:
    """Give a waiting claim to one run of the agent."""
    if store.find(connection, claim_id)["status"] != "waiting":
        raise refuse(f"{claim_id} is not waiting, so it can't be started.")
    connection.execute(
        "UPDATE claims SET status = 'in_progress', thread_id = ? WHERE claim_id = ?",
        (thread_id, claim_id),
    )


def release(connection: Connection, claim_id: str) -> None:
    """Put a claim in progress back in the queue."""
    if store.find(connection, claim_id)["status"] != "in_progress":
        raise refuse(f"{claim_id} is not in progress, so it can't be released.")
    set_status(connection, claim_id, "waiting")


def add_step(connection: Connection, claim_id: str, step: StepInput) -> Step:
    """Record a step of the claim's latest run."""
    thread_id = store.find(connection, claim_id)["thread_id"]
    if thread_id is None:
        raise refuse(f"{claim_id} has not been started, so it has no steps.")
    row = connection.execute(
        "INSERT INTO steps (claim_id, thread_id, kind, name, detail, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?) RETURNING *",
        (claim_id, thread_id, step.kind, step.name, step.detail, now()),
    ).fetchone()
    return Step(**dict(row))


def decide(connection: Connection, claim_id: str, decision: DecisionInput) -> None:
    """Record the decision, and hold a payout over the limit for sign-off."""
    if store.find(connection, claim_id)["status"] != "in_progress":
        raise refuse(f"{claim_id} is not in progress, so it can't be decided.")
    connection.execute(
        "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?)",
        (
            claim_id,
            decision.decision,
            decision.payout,
            decision.reason,
            decision.policy_section,
            now(),
        ),
    )
    over_limit = decision.payout > approval_limit(connection)
    set_status(
        connection, claim_id, "waiting_for_sign_off" if over_limit else "decided"
    )


def sign_off(connection: Connection, claim_id: str, handler_id: str) -> None:
    """Record a handler's sign-off."""
    if store.find(connection, claim_id)["status"] != "waiting_for_sign_off":
        raise refuse(f"{claim_id} is not waiting for sign-off.")
    handlers = {row.handler_id: row for row in store.list_handlers(connection)}
    if handler_id not in handlers:
        raise HTTPException(404, f"There is no handler {handler_id}.")
    if not handlers[handler_id].can_approve_over_limit:
        raise refuse(f"{handlers[handler_id].name} can't sign off payouts.")
    connection.execute(
        "INSERT INTO sign_offs VALUES (?, ?, ?)", (claim_id, handler_id, now())
    )
    set_status(connection, claim_id, "decided")


def pay(connection: Connection, claim_id: str, amount: float) -> None:
    """Record a payment, if the claim is approved, signed off and unpaid."""
    claim = store.get_claim(connection, claim_id)
    if claim.decision is None or claim.decision.decision != "approve":
        raise refuse(f"{claim_id} is not approved, so it can't be paid.")
    payout = claim.decision.payout
    if payout > approval_limit(connection) and claim.sign_off is None:
        raise refuse(
            f"The payout of ${payout:,.2f} needs a handler's sign-off before payment."
        )
    if claim.payment:
        raise refuse(f"{claim_id} is already paid.")
    if amount != payout:
        raise refuse(
            f"The amount ${amount:,.2f} is not the approved payout of ${payout:,.2f}."
        )
    connection.execute(
        "INSERT INTO payments VALUES (?, ?, ?)", (claim_id, amount, now())
    )
