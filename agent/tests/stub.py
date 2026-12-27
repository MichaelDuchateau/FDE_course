from typing import Any

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name: str, **args: Any) -> AIMessage:
    """Return a reply that calls one tool."""
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}]
    )


def decide(decision: str, payout: float) -> AIMessage:
    """Return a reply that records a decision."""
    return call(
        "record_decision",
        decision=decision,
        payout=payout,
        reason="The wording settles it.",
        policy_section=3,
    )


def stub(*replies: AIMessage | str) -> StubModel:
    """Return a model that gives these replies in turn."""
    return StubModel(
        messages=iter(
            AIMessage(content=reply) if isinstance(reply, str) else reply
            for reply in replies
        )
    )
