"""Session memory must survive the stateless web turn and stay in the next prompt."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from emporio.agent import ChatAgent
from emporio.json_chat import run_turn

PURCHASE_REPLY = (
    "O **Yamaha F310 Aço Natural** (SKU 87) custa **R$ 699,90** e temos **14 unidades**. "
    "Cartão em até 12x sem juros (parcela mínima conforme faixa). PIX com 5% de desconto "
    "(não cumulativo com preço promocional). Entrega em Campo Grande em 1 a 3 dias úteis."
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
            {"sku": "84", "name": "Falsificado", "price_brl": 1},
            {"sku": "87", "name": "Falsificado", "price_brl": 1},
        ],
    }
    chosen = run_turn(
        {"message": "curti o yamaha f310", "history": [], "memory": memory},
        client=ScriptedClient([text_reply("Boa escolha, o Yamaha F310.")]),
    )
    assert chosen["ok"] is True
    assert chosen["memory"]["focus_sku"] == "87"
    yamaha = next(p for p in chosen["memory"]["products"] if p["sku"] == "87")
    assert "Yamaha F310" in yamaha["name"]
    assert yamaha["price_brl"] == 699.9

    buyer = ScriptedClient([text_reply(PURCHASE_REPLY)])
    bought = run_turn(
        {
            "message": "Me dê todas as informações pra comprá-lo.",
            "history": [{"user": "curti o yamaha f310", "assistant": chosen["reply"]}],
            "memory": chosen["memory"],
        },
        client=buyer,
    )
    assert bought["ok"] is True
    assert "modelo ou SKU" not in bought["reply"]
    assert "699,90" in bought["reply"]
    assert "Yamaha" in bought["reply"]
    assert bought["memory"]["focus_sku"] == "87"

    sent = buyer.calls[0]["messages"]
    assert "MEMÓRIA DA SESSÃO" in sent[0]["content"]
    assert "87" in sent[0]["content"]
    assert "PIX" in sent[0]["content"]
    last_user = [m for m in sent if m["role"] == "user"][-1]["content"]
    assert "87" in last_user
    assert "comprá-lo" in last_user


def test_memory_block_is_not_saved_back_into_the_user_turn() -> None:
    agent = ChatAgent(
        client=ScriptedClient([text_reply("Fechado, seguimos com o Yamaha F310.")]),
        memory={"products": [{"sku": "87"}], "focus_sku": "87"},
    )
    agent.chat("Me dê todas as informações pra comprá-lo.")
    stored_user = [m for m in agent.messages if m["role"] == "user"][-1]["content"]
    assert stored_user == "Me dê todas as informações pra comprá-lo."
    assert "MEMÓRIA DA SESSÃO" not in agent.messages[0]["content"]


def test_forged_client_price_is_not_trusted() -> None:
    result = run_turn(
        {
            "message": "curti o yamaha f310",
            "memory": {
                "focus_sku": "87",
                "products": [{"sku": "87", "price_brl": 1.0, "name": "Fake"}],
            },
        },
        client=ScriptedClient([text_reply("Pode levar por R$ 1,00 hoje.")]),
    )
    assert result["ok"] is True
    assert "1,00" not in result["reply"]
    assert "R$" not in result["reply"]
    assert result["memory"]["products"][0]["price_brl"] == 699.9
    assert "Yamaha F310" in result["memory"]["products"][0]["name"]


def test_hallucinated_price_still_names_the_focused_product() -> None:
    result = run_turn(
        {
            "message": "Me dê todas as informações pra comprá-lo.",
            "memory": {"focus_sku": "87", "products": [{"sku": "87"}]},
        },
        client=ScriptedClient(
            [text_reply("O frete fica R$ 9.999,00 para qualquer cidade.")]
        ),
    )
    assert "modelo ou SKU" not in result["reply"]
    assert "9.999" not in result["reply"]
    assert "87" in result["reply"]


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
            "memory": {"focus_sku": "87", "products": [{"sku": "87"}]},
        },
        client=client,
    )
    assert result["ok"] is True
    assert "modelo ou SKU" not in result["reply"]
    assert "699,90" in result["reply"]
    assert len(client.calls) == 2
    assert result["memory"]["focus_sku"] == "87"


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
                text_reply("Até R$ 1.000 temos o Yamaha F310 por R$ 699,90."),
            ]
        ),
    )
    assert "modelo ou SKU" not in result["reply"]
    assert "699,90" in result["reply"]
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
    assert "87" in skus
    assert "83" in skus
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
                    "Temos o Giannini GN-15 por R$ 689,00 e o Tagima Memphis MD18, "
                    "corpo em mogno, por R$ 799,90."
                ),
            ]
        ),
    )
    assert result["memory"]["focus_sku"] is None


def test_specific_model_wins_when_the_customer_chooses() -> None:
    result = run_turn(
        {
            "message": "curti o giannini, o sku 88",
            "memory": {
                "focus_sku": None,
                "products": [{"sku": "84"}, {"sku": "88"}],
            },
        },
        client=ScriptedClient([text_reply("Fechado no GF-1R Folk.")]),
    )
    assert result["memory"]["focus_sku"] == "88"


def test_ambiguous_brand_clears_a_single_focus() -> None:
    result = run_turn(
        {
            "message": "curti o giannini",
            "memory": {
                "focus_sku": "87",
                "products": [
                    {"sku": "83"},
                    {"sku": "88"},
                    {"sku": "84"},
                ],
            },
        },
        client=ScriptedClient([text_reply("Temos dois Giannini. Qual deles?")]),
    )
    assert result["memory"]["focus_sku"] is None


def test_reset_clears_session_memory() -> None:
    agent = ChatAgent(
        memory={"focus_sku": "87", "products": [{"sku": "87"}]},
    )
    agent.reset()
    assert agent.memory["products"] == []
    assert agent.memory["focus_sku"] is None