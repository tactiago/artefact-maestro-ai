from emporio.response_checks import block_unverified_price_claims, extract_prices_from_text


def test_blocks_unauthorized_price() -> None:
    reply = "O Takamine GD20 custa R$ 1.899,00 hoje."
    sanitized = block_unverified_price_claims(reply, allowed_prices=set())
    assert "R$" not in sanitized
    assert "consultar" in sanitized.lower()


def test_allows_price_from_tool() -> None:
    reply = "O Takamine GD20 está R$ 1.899,00 com estoque."
    sanitized = block_unverified_price_claims(reply, allowed_prices={1899.0})
    assert "1.899,00" in sanitized


def test_thousand_separator_without_cents_is_one_thousand() -> None:
    assert extract_prices_from_text("opções até R$ 1.000 aqui") == {1000.0}


def test_customer_budget_does_not_wipe_verified_prices() -> None:
    reply = "Até R$ 1.000 temos o Michael por R$ 699,00."
    sanitized = block_unverified_price_claims(
        reply,
        allowed_prices={699.0},
        echoed_prices={1000.0},
    )
    assert "699,00" in sanitized
    assert "1.000" in sanitized