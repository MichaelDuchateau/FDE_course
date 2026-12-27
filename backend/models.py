"""The shapes of the API's inputs and outputs."""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, model_validator

Status = Literal["waiting", "in_progress", "waiting_for_sign_off", "decided"]
DecisionType = Literal["approve", "decline", "refer"]
StepKind = Literal["message", "tool_call", "tool_result"]


def whole_cents(amount: float) -> float:
    """Reject an amount with a fraction of a cent."""
    if amount != round(amount, 2):
        raise ValueError("an amount has at most two decimal places")
    return amount


Money = Annotated[float, Field(ge=0, allow_inf_nan=False), AfterValidator(whole_cents)]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class PolicySection(BaseModel):
    number: int
    title: str
    text: str


class Decision(BaseModel):
    decision: DecisionType
    payout: float
    reason: str
    policy_section: PolicySection
    decided_at: str


class SignOff(BaseModel):
    handler_id: str
    handler_name: str
    signed_off_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    submitted_on: str
    amount_claimed: float
    status: Status
    decision: DecisionType | None
    payout: float | None
    paid: bool


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_name: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    amount_claimed: float
    documents: list[Document]
    status: Status
    decision: Decision | None
    sign_off: SignOff | None
    payment: Payment | None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Plan(BaseModel):
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float


class AddOn(BaseModel):
    name: str
    effect: str
    electronics_per_item_limit: float | None = None


class Policy(BaseModel):
    policy_id: str
    status: str
    purchased_on: str
    trip: Trip
    travelers: list[str]
    plan: Plan
    add_ons: list[AddOn]


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


class Text(BaseModel):
    text: str


class Step(BaseModel):
    step_id: int
    thread_id: str
    kind: StepKind
    name: str
    detail: str
    created_at: str


class StartInput(BaseModel):
    thread_id: str = Field(min_length=1)


class StepInput(BaseModel):
    kind: StepKind
    name: str
    detail: str


class DecisionInput(BaseModel):
    decision: DecisionType
    payout: Money
    reason: str = Field(min_length=1)
    policy_section: int = Field(ge=1, le=12)

    @model_validator(mode="after")
    def payout_matches_decision(self) -> Self:
        """Require a payout for an approval and none for anything else."""
        if self.decision == "approve" and self.payout == 0:
            raise ValueError("an approval needs a payout above zero")
        if self.decision != "approve" and self.payout > 0:
            raise ValueError("only an approval has a payout")
        return self


class SignOffInput(BaseModel):
    handler_id: str


class PaymentInput(BaseModel):
    amount: Money
