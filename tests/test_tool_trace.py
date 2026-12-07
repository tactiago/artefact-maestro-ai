from __future__ import annotations

from emporio.tool_trace import collect_tool_events, format_tool_line


def test_collect_tool_events_pairs_results() -> None:
    messages = [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "c1",
                    "function": {
                        "name": "search_products",
                        "arguments": '{"category": "violão", "max_price_brl": 1000}',
                    },
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "c1",
            "content": '{"ok": true, "count": 9, "products": []}',
        },
    ]
    events = collect_tool_events(messages)
    assert len(events) == 1
    assert events[0]["tool"] == "search_products"
    line = format_tool_line(events[0])
    assert "search_products" in line
    assert "9 itens" in line
