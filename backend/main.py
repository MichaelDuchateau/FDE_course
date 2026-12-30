"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from backend import db, rules, seed, store, wording
from backend.models import (
    Claim,
    ClaimSummary,
    DecisionInput,
    Handler,
    PaymentInput,
    Policy,
    PreviousClaim,
    SignOffInput,
    StartInput,
    Step,
    StepInput,
    Text,
)

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Load the business data the first time the backend starts."""
    seed.seed_if_new()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List the claims in queue order."""
    with db.connect() as connection:
        return store.list_claims(connection)


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Read one claim in full, with its decision, sign-off and payment."""
    with db.connect() as connection:
        return store.get_claim(connection, claim_id)


@app.get("/api/claims/{claim_id}/policy", operation_id="get_claim_policy")
def get_claim_policy(claim_id: str) -> Policy:
    """Read the policy a claim is made on, with its plan's limits and add-ons."""
    with db.connect() as connection:
        return store.get_policy(connection, claim_id)


@app.get("/api/claims/{claim_id}/history", operation_id="get_claim_history")
def get_claim_history(claim_id: str) -> list[PreviousClaim]:
    """List the earlier claims of the customer who made a claim."""
    with db.connect() as connection:
        return store.get_history(connection, claim_id)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Read the policy wording."""
    return Text(text=wording.text())


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Read the agent's instructions."""
    return Text(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    with db.connect() as connection:
        return store.list_handlers(connection)


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, body: StartInput) -> Claim:
    """Start work on a waiting claim."""
    with db.transaction() as connection:
        rules.start(connection, claim_id, body.thread_id)
        return store.get_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/release", operation_id="release_claim")
def release_claim(claim_id: str) -> Claim:
    """Put a claim in progress back in the queue."""
    with db.transaction() as connection:
        rules.release(connection, claim_id)
        return store.get_claim(connection, claim_id)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[Step]:
    """List the steps of the agent's latest run on a claim."""
    with db.connect() as connection:
        return store.list_steps(connection, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, body: StepInput) -> Step:
    """Record a step of the agent's run on a claim."""
    with db.transaction() as connection:
        return rules.add_step(connection, claim_id, body)


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, body: DecisionInput) -> Claim:
    """Record the decision on a claim in progress."""
    with db.transaction() as connection:
        rules.decide(connection, claim_id, body)
        return store.get_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, body: SignOffInput) -> Claim:
    """Sign off a payout over the approval limit."""
    with db.transaction() as connection:
        rules.sign_off(connection, claim_id, body.handler_id)
        return store.get_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, body: PaymentInput) -> Claim:
    """Pay an approved claim the amount of its payout."""
    with db.transaction() as connection:
        rules.pay(connection, claim_id, body.amount)
        return store.get_claim(connection, claim_id)
