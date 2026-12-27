"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from backend import db, seed, store, wording
from backend.models import (
    Claim,
    ClaimSummary,
    Handler,
    Policy,
    PreviousClaim,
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
