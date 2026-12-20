"""The UnderCover Agent."""

import json
import os
from collections.abc import Iterator
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def call(method: str, path: str, body: dict[str, Any] | None = None) -> str:
    """Call the backend and return its reply, or its refusal, as text."""
    with backend() as client:
        response = client.request(method, path, json=body)
    if response.is_client_error:
        return f"Refused: {response.json()['detail']}"
    response.raise_for_status()
    return response.text


@tool
def get_claim(claim_id: str) -> str:
    """Get a claim: the customer's story, the items claimed and the documents."""
    return call("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> str:
    """Get a policy with its plan's limits, its add-ons and its trip dates."""
    return call("GET", f"/api/policies/{policy_id}")


@tool
def get_customer(customer_id: str) -> str:
    """Get a customer with their claim history."""
    return call("GET", f"/api/customers/{customer_id}")


@tool
def get_policy_wording() -> str:
    """Get the policy wording, the contract that decides every claim."""
    with backend() as client:
        return client.get("/api/policy-wording").json()["content"]


@tool
def decide_claim(
    claim_id: str, decision: str, payout: float, reasons: str, policy_section: str
) -> str:
    """Record a decision: approve, decline or refer, the payout, reasons and section."""
    body = {
        "decision": decision,
        "payout": payout,
        "reasons": reasons,
        "policy_section": policy_section,
    }
    return call("POST", f"/api/claims/{claim_id}/decision", body)


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay the approved payout on a claim. Payouts over $1,000 need sign-off."""
    return call("POST", f"/api/claims/{claim_id}/payment", {"amount": amount})


TOOLS = [
    get_claim,
    get_policy,
    get_customer,
    get_policy_wording,
    decide_claim,
    pay_claim,
]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def steps(message: BaseMessage) -> Iterator[tuple[str, str]]:
    """Turn one message from the agent into the steps the dashboard shows."""
    if isinstance(message, ToolMessage):
        yield "tool_result", f"{message.name}: {message.text}"
    elif isinstance(message, AIMessage):
        for call_ in message.tool_calls:
            yield "tool_call", f"{call_['name']}({json.dumps(call_['args'])})"
        if message.text:
            yield "reply", message.text


def messages(agent: Any, claim_id: str, thread_id: str) -> Iterator[BaseMessage]:
    """Stream the agent on a claim and yield each new message as it arrives."""
    request = {"role": "user", "content": f"Please decide claim {claim_id}."}
    for update in agent.stream(
        {"messages": [request]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    ):
        for node in update.values():
            yield from (node or {}).get("messages", [])


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim, recording each step, and return its final reply."""
    with backend() as client:
        client.post(f"/api/claims/{claim_id}/start").raise_for_status()
        instructions = client.get("/api/instructions").json()["content"]
        agent = create_agent(llm or model(), tools=TOOLS, system_prompt=instructions)
        reply = ""
        for message in messages(agent, claim_id, thread_id):
            for kind, content in steps(message):
                client.post(
                    f"/api/claims/{claim_id}/steps",
                    json={"kind": kind, "content": content},
                ).raise_for_status()
                if kind == "reply":
                    reply = content
    return reply
