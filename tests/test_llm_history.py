from types import SimpleNamespace

from emporio.llm import assistant_message_from_completion, explain_api_error


def _tool_call(signature: str | None) -> SimpleNamespace:
    extra = {"google": {"thought_signature": signature}} if signature else None
    return SimpleNamespace(
        id="call_1",
        type="function",
        function=SimpleNamespace(name="search_products", arguments='{"category":"guitarra"}'),
        extra_content=extra,
    )


def test_preserves_gemini_thought_signature_on_tool_call() -> None:
    msg = SimpleNamespace(content=None, tool_calls=[_tool_call("sig-abc")], extra_content=None)
    payload = assistant_message_from_completion(msg)
    assert payload["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "sig-abc"
    assert payload["tool_calls"][0]["function"]["name"] == "search_products"


def test_omits_extra_content_when_provider_did_not_send_one() -> None:
    msg = SimpleNamespace(content="Olá", tool_calls=[_tool_call(None)], extra_content=None)
    payload = assistant_message_from_completion(msg)
    assert "extra_content" not in payload
    assert "extra_content" not in payload["tool_calls"][0]


def test_preserves_message_level_signature() -> None:
    msg = SimpleNamespace(
        content="Temos 3 unidades.",
        tool_calls=None,
        extra_content={"google": {"thought_signature": "sig-text"}},
    )
    payload = assistant_message_from_completion(msg)
    assert payload["extra_content"]["google"]["thought_signature"] == "sig-text"
    assert "tool_calls" not in payload


def test_explain_api_error_reads_gemini_list_body() -> None:
    exc = SimpleNamespace(
        body=[{"error": {"code": 400, "message": "Function call is missing a thought_signature"}}],
    )
    assert explain_api_error(exc) == "Function call is missing a thought_signature"  # type: ignore[arg-type]
