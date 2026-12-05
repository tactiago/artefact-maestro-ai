from emporio.response_checks import block_unverified_price_claims


def test_blocks_unauthorized_price() -> None:
    reply = "O Takamine GD20 custa R$ 1.899,00 hoje."
    sanitized = block_unverified_price_claims(reply, allowed_prices=set())
    assert "R$" not in sanitized
    assert "consultar" in sanitized.lower()


def test_allows_price_from_tool() -> None:
    reply = "O Takamine GD20 está R$ 1.899,00 com estoque."
    sanitized = block_unverified_price_claims(reply, allowed_prices={1899.0})
    assert "1.899,00" in sanitized