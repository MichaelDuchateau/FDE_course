import shutil

import pytest
from fastapi.testclient import TestClient

from backend import seed
from backend.main import app


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_list_claims_in_queue_order(client):
    claims = client.get("/api/claims").json()
    assert [claim["claim_id"] for claim in claims] == [
        f"CLM-{number}" for number in range(1001, 1026)
    ]
    assert {claim["status"] for claim in claims} == {"waiting"}
    assert claims[0]["customer_name"] == "Maya Patel"
    assert claims[0]["decision"] is None
    assert claims[0]["paid"] is False


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["amount_claimed"] == 420
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["decision"] is None


def test_policy_has_plan_limits_and_add_ons(client):
    policy = client.get("/api/claims/CLM-1009/policy").json()
    assert policy["plan"]["name"] == "UnderCover Premium"
    assert policy["plan"]["per_item_limit"] == 300
    assert policy["add_ons"][0]["name"] == "Electronics Plus"
    assert policy["add_ons"][0]["electronics_per_item_limit"] == 1200


def test_history_has_only_earlier_claims(client):
    history = client.get("/api/claims/CLM-1001/history").json()
    assert [claim["claim_id"] for claim in history] == ["CLM-0412"]
    assert set(history[0]) == {
        "claim_id",
        "filed_on",
        "incident_date",
        "claim_type",
        "summary",
        "outcome",
        "amount_paid",
    }


@pytest.mark.parametrize("path", ["", "/policy", "/history"])
def test_unknown_claim(client, path):
    response = client.get(f"/api/claims/CLM-9999{path}")
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no claim CLM-9999."}


def test_wording_instructions_and_handlers(client):
    assert (
        "## 9. General exclusions" in client.get("/api/policy-wording").json()["text"]
    )
    assert "UnderCover Agent" in client.get("/api/instructions").json()["text"]
    handlers = client.get("/api/handlers").json()
    assert [handler["name"] for handler in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]


def test_seeds_without_the_answer_key(client, tmp_path):
    data = tmp_path / "data"
    shutil.copytree(seed.DATA, data, ignore=shutil.ignore_patterns("evals", "security"))
    seed.reset(data)
    assert len(client.get("/api/claims").json()) == 25


def test_startup_loads_a_new_database_and_keeps_an_existing_one(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "new.db"))
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
    monkeypatch.setattr(seed, "reset", lambda: pytest.fail("the data was reset"))
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25


def test_every_operation_is_described_and_has_no_optional_input(client):
    schema = client.get("/openapi.json").json()
    operations = [op for path in schema["paths"].values() for op in path.values()]
    for operation in operations:
        assert not operation["operationId"].endswith(("_get", "_post"))
        assert operation["description"]
        assert "\n" not in operation["description"]
        assert all(item["required"] for item in operation.get("parameters", []))
        if body := operation.get("requestBody"):
            reference = body["content"]["application/json"]["schema"]["$ref"]
            model = schema["components"]["schemas"][reference.split("/")[-1]]
            assert body["required"]
            assert set(model["required"]) == set(model["properties"])
