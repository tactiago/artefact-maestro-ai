from types import SimpleNamespace
from typing import Any

from emporio.agent import ChatAgent
from emporio.policies import search_policies


class ScriptedClient:
    def __init__(self, replies: list[Any]) -> None:
        self._replies = list(replies)
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs: Any) -> Any:
        if not self._replies:
            raise AssertionError("LLM script exhausted")
        return self._replies.pop(0)


def text_reply(content: str) -> SimpleNamespace:
    message = SimpleNamespace(content=content, tool_calls=None, extra_content=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_policy_search_address() -> None:
    hits = search_policies("endereço loja Campo Grande")
    blob = " ".join(h["excerpt"] for h in hits)
    assert "Afonso Pena" in blob


def test_address_question_records_policy_search_when_model_skips_tool() -> None:
    skipped = "Ficamos na Av. Afonso Pena, 2847."
    grounded = "A loja fica na Av. Afonso Pena, 2847 — Centro."
    agent = ChatAgent(
        client=ScriptedClient([text_reply(skipped), text_reply(grounded)]),
        model="test",
    )
    reply = agent.chat("Qual o endereço da loja?")
    tools = [event["tool"] for event in agent.tool_events()]
    assert "search_store_policies" in tools
    assert any(event.get("synthetic") for event in agent.tool_events())
    assert reply == grounded


def test_return_question_records_policy_search_when_model_skips_tool() -> None:
    skipped = "Pode devolver em 7 dias."
    grounded = "No site, o arrependimento vale por 7 dias corridos."
    agent = ChatAgent(
        client=ScriptedClient([text_reply(skipped), text_reply(grounded)]),
        model="test",
    )
    reply = agent.chat("Me arrependi da minha compra, posso devolver meu pedido?")
    tools = [event["tool"] for event in agent.tool_events()]
    assert "search_store_policies" in tools
    assert reply == grounded
