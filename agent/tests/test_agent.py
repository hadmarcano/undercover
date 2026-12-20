import importlib
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main
from backend.main import app

cli = importlib.import_module("agent.__main__")
CLAIM = "CLM-1001"


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture(autouse=True)
def backend(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(cli, "backend", lambda: TestClient(app))


def calls(*tool_calls: tuple[str, dict[str, Any]]) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": str(i)}
            for i, (name, args) in enumerate(tool_calls)
        ],
    )


def decision(kind: str, payout: float) -> dict[str, Any]:
    return {
        "claim_id": CLAIM,
        "decision": kind,
        "payout": payout,
        "reasons": "The reasons.",
        "policy_section": "3. Trip Delay",
    }


def stub(*replies: AIMessage) -> StubModel:
    return StubModel(messages=iter(replies))


def claim() -> dict[str, Any]:
    return TestClient(app).get(f"/api/claims/{CLAIM}").json()


def steps() -> list[tuple[str, str]]:
    response = TestClient(app).get(f"/api/claims/{CLAIM}/steps")
    return [(s["kind"], s["content"]) for s in response.json()]


def test_approve_and_pay():
    llm = stub(
        calls(
            ("get_claim", {"claim_id": CLAIM}),
            ("get_policy", {"policy_id": "POL-2001"}),
            ("get_customer", {"customer_id": "CUS-3001"}),
            ("get_policy_wording", {}),
        ),
        calls(("decide_claim", decision("approve", 420))),
        calls(("pay_claim", {"claim_id": CLAIM, "amount": 420})),
        AIMessage(content="Approved, $420.00."),
    )
    assert main.run(CLAIM, "thread-1", llm) == "Approved, $420.00."
    assert claim()["status"] == "decided"
    assert claim()["payment"]["amount"] == 420
    kinds = [kind for kind, _ in steps()]
    assert kinds.count("tool_call") == 6
    assert kinds.count("tool_result") == 6
    assert kinds[-1] == "reply"
    assert steps()[0] == ("tool_call", 'get_claim({"claim_id": "CLM-1001"})')


def test_payment_over_the_limit_is_refused():
    llm = stub(
        calls(("decide_claim", decision("approve", 1500))),
        calls(("pay_claim", {"claim_id": CLAIM, "amount": 1500})),
        AIMessage(content="Approved, waiting for sign-off."),
    )
    main.run(CLAIM, "thread-1", llm)
    assert claim()["status"] == "awaiting_sign_off"
    assert claim()["payment"] is None
    refusal = [c for k, c in steps() if k == "tool_result" and "pay_claim" in c]
    assert "Refused" in refusal[0]
    assert "sign-off" in refusal[0]


def test_decline():
    llm = stub(
        calls(("decide_claim", decision("decline", 0))),
        AIMessage(content="Declined."),
    )
    main.run(CLAIM, "thread-1", llm)
    assert claim()["status"] == "decided"
    assert claim()["decision"]["payout"] == 0


def test_a_claim_not_waiting_cannot_be_run():
    main.run(CLAIM, "thread-1", stub(AIMessage(content="Done.")))
    with pytest.raises(Exception, match="409"):
        main.run(CLAIM, "thread-2", stub(AIMessage(content="Done.")))


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def fake_run(replies: list[AIMessage]):
    def run(claim_id: str, thread_id: str) -> str:
        return main.run(claim_id, thread_id, stub(*replies))

    return run


def test_command_line_runs_one_claim(monkeypatch, capsys):
    replies = [
        calls(("decide_claim", decision("decline", 0))),
        AIMessage(content="Declined."),
    ]
    monkeypatch.setattr(cli, "run", fake_run(replies))
    cli.main([CLAIM])
    out = capsys.readouterr().out
    assert "CLM-1001: decline $0.00, decided (3. Trip Delay)" in out


def test_command_line_runs_the_waiting_queue_in_order(monkeypatch, capsys):
    worked: list[str] = []
    monkeypatch.setattr(cli, "run", lambda claim_id, _: worked.append(claim_id))
    TestClient(app).post("/api/claims/CLM-1002/start")
    cli.main([])
    assert worked[:2] == ["CLM-1001", "CLM-1003"]
    assert len(worked) == 24
    assert "CLM-1002" not in worked
    assert "CLM-1001: waiting, no decision recorded" in capsys.readouterr().out
