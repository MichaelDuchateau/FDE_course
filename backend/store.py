"""Reads the claims records."""

import json
import sqlite3
from typing import Any

from fastapi import HTTPException

from backend import wording
from backend.models import (
    AddOn,
    Claim,
    ClaimSummary,
    Decision,
    Handler,
    Payment,
    Plan,
    Policy,
    PreviousClaim,
    SignOff,
    Step,
)

type Connection = sqlite3.Connection


def find(connection: Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim's row, or a 404 if there is no such claim."""
    row = connection.execute(
        "SELECT claims.*, customers.record AS customer, policies.record AS policy "
        "FROM claims JOIN customers USING (customer_id) JOIN policies USING (policy_id)"
        " WHERE claim_id = ?",
        (claim_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}.")
    return row


def records(connection: Connection, table: str) -> list[dict[str, Any]]:
    """Return every record in one of the tables of business data."""
    rows = connection.execute(f"SELECT record FROM {table} ORDER BY rowid")  # noqa: S608
    return [json.loads(row["record"]) for row in rows]


def list_claims(connection: Connection) -> list[ClaimSummary]:
    """Return the queue in order."""
    rows = connection.execute(
        "SELECT claims.record, status, decision, payout, "
        "customers.record AS customer, payments.claim_id IS NOT NULL AS paid "
        "FROM claims JOIN customers USING (customer_id) "
        "LEFT JOIN decisions USING (claim_id) LEFT JOIN payments USING (claim_id) "
        "ORDER BY position"
    )
    return [
        ClaimSummary(
            **{
                **json.loads(row["record"]),
                "customer_name": json.loads(row["customer"])["name"],
                "status": row["status"],
                "decision": row["decision"],
                "payout": row["payout"],
                "paid": row["paid"],
            }
        )
        for row in rows
    ]


def get_claim(connection: Connection, claim_id: str) -> Claim:
    """Return one claim with its decision, sign-off and payment."""
    row = find(connection, claim_id)
    return Claim(
        **{
            **json.loads(row["record"]),
            "customer_name": json.loads(row["customer"])["name"],
            "status": row["status"],
            "decision": get_decision(connection, claim_id),
            "sign_off": get_sign_off(connection, claim_id),
            "payment": get_payment(connection, claim_id),
        }
    )


def get_decision(connection: Connection, claim_id: str) -> Decision | None:
    """Return the decision on a claim, if there is one."""
    row = connection.execute(
        "SELECT * FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        return None
    section = wording.sections()[row["policy_section"]]
    return Decision(**{**dict(row), "policy_section": section})


def get_sign_off(connection: Connection, claim_id: str) -> SignOff | None:
    """Return the sign-off on a claim, if there is one."""
    row = connection.execute(
        "SELECT sign_offs.*, record FROM sign_offs JOIN handlers USING (handler_id) "
        "WHERE claim_id = ?",
        (claim_id,),
    ).fetchone()
    if row is None:
        return None
    return SignOff(**dict(row), handler_name=json.loads(row["record"])["name"])


def get_payment(connection: Connection, claim_id: str) -> Payment | None:
    """Return the payment of a claim, if there is one."""
    row = connection.execute(
        "SELECT * FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    return Payment(**dict(row)) if row else None


def get_policy(connection: Connection, claim_id: str) -> Policy:
    """Return the policy a claim is made on, with its plan and add-ons."""
    policy = json.loads(find(connection, claim_id)["policy"])
    plans = {plan["plan"]: Plan(**plan) for plan in records(connection, "plans")}
    add_ons = {row["add_on"]: AddOn(**row) for row in records(connection, "add_ons")}
    return Policy(
        **{
            **policy,
            "plan": plans[policy["plan"]],
            "add_ons": [add_ons[name] for name in policy["add_ons"]],
        }
    )


def get_history(connection: Connection, claim_id: str) -> list[PreviousClaim]:
    """Return the customer's earlier claims."""
    customer = json.loads(find(connection, claim_id)["customer"])
    return [PreviousClaim(**claim) for claim in customer["previous_claims"]]


def list_handlers(connection: Connection) -> list[Handler]:
    """Return the claims handlers."""
    return [Handler(**record) for record in records(connection, "handlers")]


def list_steps(connection: Connection, claim_id: str) -> list[Step]:
    """Return the steps of the latest run on a claim."""
    thread_id = find(connection, claim_id)["thread_id"]
    rows = connection.execute(
        "SELECT * FROM steps WHERE claim_id = ? AND thread_id = ? ORDER BY step_id",
        (claim_id, thread_id),
    )
    return [Step(**dict(row)) for row in rows]
