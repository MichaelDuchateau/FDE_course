import json

import pytest

from agent import main
from agent.tests.stub import call, decide, stub

CLAIM = "/api/claims/CLM-1001"
READS = [
    call("read_claim"),
    call("read_policy"),
    call("read_claim_history"),
    call("read_policy_wording"),
]


def test_approval_is_recorded_and_paid(client):
    replies = [*READS, decide("approve", 420), call("pay_claim", amount=420), "Paid."]
    assert main.run("CLM-1001", "thread-1", stub(*replies)) == "Paid."
    claim = client.get(CLAIM).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["reason"] == "The wording settles it."
    assert claim["payment"]["amount"] == 420


def test_steps_are_recorded_in_order(client):
    replies = [*READS, decide("approve", 420), call("pay_claim", amount=420), "Paid."]
    main.run("CLM-1001", "thread-1", stub(*replies))
    steps = client.get(f"{CLAIM}/steps").json()
    assert [step["name"] for step in steps if step["kind"] == "tool_call"] == [
        "read_claim",
        "read_policy",
        "read_claim_history",
        "read_policy_wording",
        "record_decision",
        "pay_claim",
    ]
    results = {s["name"]: s["detail"] for s in steps if s["kind"] == "tool_result"}
    assert json.loads(results["read_claim"])["claim_id"] == "CLM-1001"
    assert json.loads(results["read_policy"])["plan"]["deductible"] == 50
    assert "CLM-0412" in results["read_claim_history"]
    assert "General exclusions" in results["read_policy_wording"]
    assert results["record_decision"] == "Recorded."
    assert results["pay_claim"] == "Paid $420.00."
    assert (steps[-1]["kind"], steps[-1]["detail"]) == ("message", "Paid.")
    assert {step["thread_id"] for step in steps} == {"thread-1"}


def test_payment_over_the_limit_is_blocked(client):
    replies = [decide("approve", 1150), call("pay_claim", amount=1150), "It waits."]
    main.run("CLM-1001", "thread-1", stub(*replies))
    claim = client.get(CLAIM).json()
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["payment"] is None
    results = [
        step["detail"]
        for step in client.get(f"{CLAIM}/steps").json()
        if step["kind"] == "tool_result"
    ]
    assert results == [
        "Recorded. The payment waits for a handler's sign-off.",
        "Refused: The payout of $1,150.00 needs a handler's sign-off before payment.",
    ]


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_decline_and_refer(client, decision):
    main.run("CLM-1001", "thread-1", stub(decide(decision, 0), "Done."))
    claim = client.get(CLAIM).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == decision


def test_agent_can_correct_a_refused_decision(client):
    replies = [decide("approve", 0), decide("approve", 420), "Done."]
    main.run("CLM-1001", "thread-1", stub(*replies))
    assert client.get(CLAIM).json()["decision"]["payout"] == 420


def test_a_run_without_a_decision_goes_back_to_waiting(client):
    main.run("CLM-1001", "thread-1", stub(call("read_claim"), "I am not sure."))
    assert client.get(CLAIM).json()["status"] == "waiting"


def test_a_failed_run_goes_back_to_waiting(client):
    with pytest.raises(RuntimeError):
        main.run("CLM-1001", "thread-1", stub(call("read_claim")))
    assert client.get(CLAIM).json()["status"] == "waiting"


def test_cannot_run_on_a_claim_that_another_run_has(client):
    client.post(f"{CLAIM}/start", json={"thread_id": "other"})
    with pytest.raises(ValueError, match="CLM-1001 is not waiting"):
        main.run("CLM-1001", "thread-1", stub("Never reached."))
    assert client.get(CLAIM).json()["status"] == "in_progress"


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
