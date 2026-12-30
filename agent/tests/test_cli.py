import pytest

from agent import __main__ as cli
from agent import main
from agent.tests.stub import call, decide, stub


@pytest.fixture
def replies(monkeypatch):
    """Script the model's replies for each run, in order."""
    scripts = []
    monkeypatch.setattr(main, "model", lambda: stub(*scripts.pop(0)))
    return scripts


def command(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["agent", *args])
    cli.main()


def test_one_claim(client, monkeypatch, capsys, replies):
    replies.append([decide("approve", 420), call("pay_claim", amount=420), "Paid."])
    command(monkeypatch, "CLM-1002")
    assert capsys.readouterr().out == "CLM-1002: approve $420.00, paid\n"
    assert len(cli.waiting_claims()) == 24


def test_queue_goes_on_after_a_failure(client, monkeypatch, capsys, replies):
    for number in range(1006, 1026):
        client.post(f"/api/claims/CLM-{number}/start", json={"thread_id": "other"})
    replies += [
        [decide("decline", 0), "Declined."],
        [call("read_claim")],
        ["I am not sure."],
        [decide("approve", 1150), "It waits."],
        [decide("approve", 80), "Approved."],
    ]
    with pytest.raises(SystemExit) as stopped:
        command(monkeypatch)
    assert stopped.value.code == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "CLM-1001: decline"
    assert lines[1].startswith("CLM-1002: failed. ")
    assert lines[2:] == [
        "CLM-1003: no decision, so it is waiting again",
        "CLM-1004: approve $1,150.00, waiting for sign-off",
        "CLM-1005: approve $80.00, not paid",
    ]
    assert cli.waiting_claims() == ["CLM-1002", "CLM-1003"]
