from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from emporio.agent import ChatAgent
from emporio.catalog_intent import infer_catalog_search_args, is_open_catalog_query


def test_infer_violoes_ate_mil() -> None:
    user = "Quais opções de violões disponíveis custando até R$1000?"
    args = infer_catalog_search_args(user)
    assert args is not None
    assert args["category"] == "violão"
    assert args["max_price_brl"] == 1000.0
    assert is_open_catalog_query(user)


def test_specific_price_not_open_catalog() -> None:
    user = "Quanto custa o Takamine GD20?"
    assert infer_catalog_search_args(user) is None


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


def test_catalog_injects_search_when_model_skips_tool() -> None:
    agent = ChatAgent(
        client=ScriptedClient(
            [
                text_reply("O Giannini custa R$ 620,00 e o Michael R$ 699,00."),
                text_reply(
                    "Até R$ 1.000 com estoque, o mais em conta é o Tagima Memphis AC-39 por R$ 429,90."
                ),
            ]
        ),
        model="test",
    )
    reply = agent.chat("Quais opções de violões disponíveis custando até R$1000?")
    tools = [event["tool"] for event in agent.tool_events()]
    assert "search_products" in tools
    assert "modelo ou SKU" not in reply
    assert "429,90" in reply or "429,9" in reply
    assert any(event.get("synthetic") for event in agent.tool_events())
