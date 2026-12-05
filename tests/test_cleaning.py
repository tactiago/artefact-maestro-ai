from emporio.data.cleaning import normalize_category, parse_price_brl


def test_parse_price_brl_br_format() -> None:
    assert parse_price_brl("R$ 1.899,00") == 1899.0


def test_normalize_category_accents() -> None:
    assert normalize_category("violao") == "violão"
    assert normalize_category("acessorios") == "acessório"