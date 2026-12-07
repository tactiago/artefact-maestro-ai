"""Session memory must survive the stateless web turn and stay in the next prompt."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from emporio.agent import ChatAgent
from emporio.json_chat import run_turn

PURCHASE_REPLY = (
    "O **Violão Michael VM19F Folk** (SKU VIOL-002) custa **R$ 699,00** e temos **5 unidades**. "
    "Cartão em até 10x sem juros em compras acima de R$ 300. PIX com 5% de desconto. "
    "Retirada na loja sem custo. Entrega em Campo Grande em 2 a 5 dias úteis."
)


class ScriptedClient:
    def __init__(self, replies: list[Any]) -> None:
        self._replies = list(replies)
        self.calls: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if not self._replies:
            raise AssertionError("LLM script exhausted")
        return self._replies.pop(0)


def text_reply(content: str) -> SimpleNamespace:
    message = SimpleNamespace(content=content, tool_calls=None, extra_content=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def tool_reply(name: str, arguments: dict[str, Any]) -> SimpleNamespace:
    call = SimpleNamespace(
        id="call_test",
        type="function",
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
        extra_content=None,
    )
    message = SimpleNamespace(content="", tool_calls=[call], extra_content=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_purchase_followup_uses_focused_product_instead_of_asking_sku() -> None:
    memory = {
        "focus_sku": None,
        "products": [
            {"sku": "VIOL-007", "name": "Falsificado", "price_brl": 1},
            {"sku": "VIOL-002", "name": "Falsificado", "price_brl": 1},
        ],
    }
    chosen = run_turn(
        {"message": "curti o michael", "history": [], "memory": memory},
        client=ScriptedClient([text_reply("Boa escolha, o Michael VM19F.")]),
    )
    assert chosen["ok"] is True
    assert chosen["memory"]["focus_sku"] == "VIOL-002"
    michael = next(p for p in chosen["memory"]["products"] if p["sku"] == "VIOL-002")
    assert michael["name"] == "Violão Michael VM19F Folk"
    assert michael["price_brl"] == 699.0

    buyer = ScriptedClient([text_reply(PURCHASE_REPLY)])
    bought = run_turn(
        {
            "message": "Me dê todas as informações pra comprá-lo.",
            "history": [{"user": "curti o michael", "assistant": chosen["reply"]}],
            "memory": chosen["memory"],
        },
        client=buyer,
    )
    assert bought["ok"] is True
    assert "modelo ou SKU" not in bought["reply"]
    assert "699,00" in bought["reply"]
    assert "Michael" in bought["reply"]
    assert bought["memory"]["focus_sku"] == "VIOL-002"

    sent = buyer.calls[0]["messages"]
    assert "MEMÓRIA DA SESSÃO" in sent[0]["content"]
    assert "VIOL-002" in sent[0]["content"]
    assert "PIX" in sent[0]["content"]
    last_user = [m for m in sent if m["role"] == "user"][-1]["content"]
    assert "VIOL-002" in last_user
    assert "comprá-lo" in last_user


def test_memory_block_is_not_saved_back_into_the_user_turn() -> None:
    agent = ChatAgent(
        client=ScriptedClient([text_reply("Fechado, seguimos com o Michael.")]),
        memory={"products": [{"sku": "VIOL-002"}], "focus_sku": "VIOL-002"},
    )
    agent.chat("Me dê todas as informações pra comprá-lo.")
    stored_user = [m for m in agent.messages if m["role"] == "user"][-1]["content"]
    assert stored_user == "Me dê todas as informações pra comprá-lo."
    assert "MEMÓRIA DA SESSÃO" not in agent.messages[0]["content"]


def test_forged_client_price_is_not_trusted() -> None:
    result = run_turn(
        {
            "message": "curti o michael",
            "memory": {
                "focus_sku": "VIOL-002",
                "products": [{"sku": "VIOL-002", "price_brl": 1.0, "name": "Fake"}],
            },
        },
        client=ScriptedClient([text_reply("Pode levar por R$ 1,00 hoje.")]),
    )
    assert result["ok"] is True
    assert "1,00" not in result["reply"]
    assert "R$" not in result["reply"]
    assert result["memory"]["products"][0]["price_brl"] == 699.0
    assert result["memory"]["products"][0]["name"] == "Violão Michael VM19F Folk"


def test_hallucinated_price_still_names_the_focused_product() -> None:
    result = run_turn(
        {
            "message": "Me dê todas as informações pra comprá-lo.",
            "memory": {"focus_sku": "VIOL-002", "products": [{"sku": "VIOL-002"}]},
        },
        client=ScriptedClient(
            [text_reply("O frete fica R$ 9.999,00 para qualquer cidade.")]
        ),
    )
    assert "modelo ou SKU" not in result["reply"]
    assert "9.999" not in result["reply"]
    assert "VIOL-002" in result["reply"]


def test_retries_when_model_asks_for_sku_of_focused_product() -> None:
    client = ScriptedClient(
        [
            text_reply("Me diz o modelo ou SKU que você quer que eu busco agora."),
            text_reply(PURCHASE_REPLY),
        ]
    )
    result = run_turn(
        {
            "message": "Já falei.",
            "memory": {"focus_sku": "VIOL-002", "products": [{"sku": "VIOL-002"}]},
        },
        client=client,
    )
    assert result["ok"] is True
    assert "modelo ou SKU" not in result["reply"]
    assert "699,00" in result["reply"]
    assert len(client.calls) == 2
    assert result["memory"]["focus_sku"] == "VIOL-002"


def test_still_asks_which_product_when_nothing_is_remembered() -> None:
    client = ScriptedClient(
        [text_reply("Me diz o modelo ou SKU que você quer que eu busco agora.")]
    )
    result = run_turn(
        {"message": "Me dê todas as informações pra comprá-lo.", "memory": None},
        client=client,
    )
    assert "modelo ou SKU" in result["reply"]
    assert len(client.calls) == 1


def test_budget_ceiling_keeps_the_catalog_answer() -> None:
    result = run_turn(
        {"message": "Quero um violão até uns 1000 reais", "memory": None},
        client=ScriptedClient(
            [
                tool_reply(
                    "search_products",
                    {
                        "category": "violão",
                        "max_price_brl": 1000,
                        "in_stock_only": True,
                        "limit": 10,
                    },
                ),
                text_reply("Até R$ 1.000 temos o Michael VM19F por R$ 699,00."),
            ]
        ),
    )
    assert "modelo ou SKU" not in result["reply"]
    assert "699,00" in result["reply"]
    assert "1.000" in result["reply"]


def test_search_results_are_remembered_for_the_next_turn() -> None:
    result = run_turn(
        {"message": "Quero um violão até 1000 reais", "memory": None},
        client=ScriptedClient(
            [
                tool_reply(
                    "search_products",
                    {
                        "category": "violão",
                        "max_price_brl": 1000,
                        "in_stock_only": True,
                        "limit": 10,
                    },
                ),
                text_reply("Separei alguns violões de aço até mil reais."),
            ]
        ),
    )
    skus = {p["sku"] for p in result["memory"]["products"]}
    assert "VIOL-002" in skus
    assert "VIOL-007" in skus
    assert all(p["price_brl"] >= 100 for p in result["memory"]["products"])


def test_listing_several_products_does_not_guess_a_focus() -> None:
    result = run_turn(
        {"message": "Quero um violão até uns 1000 reais", "memory": None},
        client=ScriptedClient(
            [
                tool_reply(
                    "search_products",
                    {
                        "category": "violão",
                        "max_price_brl": 1000,
                        "in_stock_only": True,
                        "limit": 10,
                    },
                ),
                text_reply(
                    "Temos o Giannini GW11-CE por R$ 620,00 e o Tagima Memphis MD18, "
                    "corpo em mogno, por R$ 799,90."
                ),
            ]
        ),
    )
    assert result["memory"]["focus_sku"] is None


def test_specific_model_wins_when_the_customer_chooses() -> None:
    result = run_turn(
        {
            "message": "curti o giannini gw11",
            "memory": {
                "focus_sku": None,
                "products": [{"sku": "VIOL-001"}, {"sku": "VIOL-007"}],
            },
        },
        client=ScriptedClient([text_reply("Fechado no GW11-CE.")]),
    )
    assert result["memory"]["focus_sku"] == "VIOL-007"


def test_ambiguous_brand_clears_a_single_focus() -> None:
    result = run_turn(
        {
            "message": "curti o giannini",
            "memory": {
                "focus_sku": "VIOL-002",
                "products": [
                    {"sku": "VIOL-001"},
                    {"sku": "VIOL-007"},
                    {"sku": "VIOL-002"},
                ],
            },
        },
        client=ScriptedClient([text_reply("Temos dois Giannini. Qual deles?")]),
    )
    assert result["memory"]["focus_sku"] is None


def test_reset_clears_session_memory() -> None:
    agent = ChatAgent(
        memory={"focus_sku": "VIOL-002", "products": [{"sku": "VIOL-002"}]},
    )
    agent.reset()
    assert agent.memory["products"] == []
    assert agent.memory["focus_sku"] is None
