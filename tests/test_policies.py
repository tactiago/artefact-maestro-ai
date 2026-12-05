from emporio.policies import search_policies


def test_policy_search_address() -> None:
    hits = search_policies("endereço loja Campo Grande")
    blob = " ".join(h["excerpt"] for h in hits)
    assert "Afonso Pena" in blob