import json

import pytest

from backend import db

CLAIM = "/api/claims/CLM-1001"


def start(client, thread_id="thread-1"):
    return client.post(f"{CLAIM}/start", json={"thread_id": thread_id})


def decide(client, decision="approve", payout=420.0, section=3):
    body = {
        "decision": decision,
        "payout": payout,
        "reason": "The delay is covered.",
        "policy_section": section,
    }
    return client.post(f"{CLAIM}/decision", json=body)


def pay(client, amount):
    return client.post(f"{CLAIM}/payment", json={"amount": amount})


def sign_off(client, handler_id="HND-01"):
    return client.post(f"{CLAIM}/sign-off", json={"handler_id": handler_id})


def add_step(client, name):
    body = {"kind": "tool_call", "name": name, "detail": ""}
    return client.post(f"{CLAIM}/steps", json=body)


def assert_refused(response, reason):
    assert response.status_code == 409
    assert response.json() == {"detail": reason}


def test_approval_within_the_limit_is_decided_and_paid(client):
    assert start(client).json()["status"] == "in_progress"
    claim = decide(client).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["payout"] == 420
    assert claim["decision"]["policy_section"]["title"] == "Trip Delay"
    assert "scheduled departure time" in claim["decision"]["policy_section"]["text"]
    assert claim["payment"] is None
    assert pay(client, 420).json()["payment"]["amount"] == 420
    summary = client.get("/api/claims").json()[0]
    assert (summary["decision"], summary["payout"], summary["paid"]) == (
        "approve",
        420,
        True,
    )


def test_payout_over_the_limit_is_blocked_until_sign_off(client):
    start(client)
    assert decide(client, payout=1150).json()["status"] == "waiting_for_sign_off"
    assert_refused(
        pay(client, 1150),
        "The payout of $1,150.00 needs a handler's sign-off before payment.",
    )
    assert client.get(CLAIM).json()["payment"] is None
    claim = sign_off(client).json()
    assert claim["status"] == "decided"
    assert claim["sign_off"]["handler_name"] == "Dana Whitfield"
    assert pay(client, 1150).json()["payment"]["amount"] == 1150
    assert_refused(pay(client, 1150), "CLM-1001 is already paid.")


@pytest.mark.parametrize(
    ("payout", "status", "payment"),
    [(1000.00, "decided", 200), (1000.01, "waiting_for_sign_off", 409)],
)
def test_the_limit_is_exact(client, payout, status, payment):
    start(client)
    assert decide(client, payout=payout).json()["status"] == status
    assert pay(client, payout).status_code == payment


def test_cannot_pay_another_amount(client):
    start(client)
    decide(client, payout=1150)
    sign_off(client)
    assert_refused(
        pay(client, 1000),
        "The amount $1,000.00 is not the approved payout of $1,150.00.",
    )
    assert client.get(CLAIM).json()["payment"] is None


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_cannot_pay_a_claim_that_is_not_approved(client, decision):
    reason = "CLM-1001 is not approved, so it can't be paid."
    start(client)
    assert_refused(pay(client, 420), reason)
    assert decide(client, decision, payout=0).json()["status"] == "decided"
    assert_refused(pay(client, 420), reason)
    assert_refused(pay(client, 0), reason)


def test_moves_that_the_state_does_not_allow(client):
    not_decidable = "CLM-1001 is not in progress, so it can't be decided."
    not_startable = "CLM-1001 is not waiting, so it can't be started."
    not_signable = "CLM-1001 is not waiting for sign-off."
    not_releasable = "CLM-1001 is not in progress, so it can't be released."

    assert_refused(decide(client), not_decidable)
    assert_refused(sign_off(client), not_signable)
    assert_refused(client.post(f"{CLAIM}/release"), not_releasable)
    start(client)
    assert_refused(start(client), not_startable)
    assert_refused(sign_off(client), not_signable)
    decide(client, payout=1150)
    assert_refused(start(client), not_startable)
    assert_refused(decide(client, payout=900), not_decidable)
    assert_refused(client.post(f"{CLAIM}/release"), not_releasable)
    sign_off(client)
    assert_refused(sign_off(client), not_signable)
    assert_refused(decide(client), not_decidable)
    assert client.get(CLAIM).json()["decision"]["payout"] == 1150


def test_release_returns_the_claim_to_the_queue(client):
    start(client)
    assert client.post(f"{CLAIM}/release").json()["status"] == "waiting"
    assert start(client).status_code == 200


def test_sign_off_needs_a_handler_with_authority(client):
    start(client)
    decide(client, payout=1150)
    assert sign_off(client, "HND-99").status_code == 404
    with db.transaction() as connection:
        record = {
            "handler_id": "HND-04",
            "name": "Sam Lee",
            "role": "Trainee",
            "can_approve_over_limit": False,
        }
        connection.execute(
            "INSERT INTO handlers VALUES (?, ?)", ("HND-04", json.dumps(record))
        )
    assert_refused(sign_off(client, "HND-04"), "Sam Lee can't sign off payouts.")
    assert client.get(CLAIM).json()["status"] == "waiting_for_sign_off"


@pytest.mark.parametrize(
    "change",
    [
        {"decision": "approve", "payout": 0},
        {"decision": "decline", "payout": 50},
        {"payout": -5},
        {"payout": 100.005},
        {"section": 13},
    ],
)
def test_rejects_a_decision_that_makes_no_sense(client, change):
    start(client)
    assert decide(client, **change).status_code == 422
    assert client.get(CLAIM).json()["status"] == "in_progress"


def test_steps_are_those_of_the_latest_run(client):
    assert_refused(
        add_step(client, "read_claim"),
        "CLM-1001 has not been started, so it has no steps.",
    )
    assert client.get(f"{CLAIM}/steps").json() == []
    start(client)
    add_step(client, "read_claim")
    add_step(client, "read_policy")
    names = [step["name"] for step in client.get(f"{CLAIM}/steps").json()]
    assert names == ["read_claim", "read_policy"]
    client.post(f"{CLAIM}/release")
    start(client, "thread-2")
    add_step(client, "read_claim")
    steps = client.get(f"{CLAIM}/steps").json()
    assert [step["thread_id"] for step in steps] == ["thread-2"]
