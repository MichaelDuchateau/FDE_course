"""The UnderCover Agent."""

import json
import os
from collections.abc import Iterator

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from agent.client import backend, refusal
from agent.tools import claim_tools

load_dotenv(override=True)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
MAX_TURNS = 50


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one waiting claim and return its final reply."""
    claim_url = f"/api/claims/{claim_id}"
    with backend() as client:
        started = client.post(f"{claim_url}/start", json={"thread_id": thread_id})
        if refused := refusal(started):
            raise ValueError(refused)
        try:
            return work(client, claim_id, thread_id, llm or model())
        finally:
            if client.get(claim_url).json()["status"] == "in_progress":
                client.post(f"{claim_url}/release").raise_for_status()


def work(
    client: httpx.Client, claim_id: str, thread_id: str, llm: BaseChatModel
) -> str:
    """Work the claim, sending each step to the backend as it happens."""
    agent = create_agent(
        llm,
        tools=claim_tools(client, claim_id),
        system_prompt=client.get("/api/instructions").json()["text"],
    )
    reply = ""
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}, "recursion_limit": MAX_TURNS},
        stream_mode="updates",
    ):
        for node in update.values():
            for message in node["messages"]:
                reply = message.text
                for step in steps(message):
                    client.post(
                        f"/api/claims/{claim_id}/steps", json=step
                    ).raise_for_status()
    return reply


def steps(message: AnyMessage) -> Iterator[dict[str, str]]:
    """Return the steps to show for one of the agent's messages."""
    if isinstance(message, AIMessage):
        if message.text:
            yield {"kind": "message", "name": "agent", "detail": message.text}
        for call in message.tool_calls:
            detail = json.dumps(call["args"]) if call["args"] else ""
            yield {"kind": "tool_call", "name": call["name"], "detail": detail}
    elif isinstance(message, ToolMessage):
        yield {
            "kind": "tool_result",
            "name": message.name or "",
            "detail": message.text,
        }
