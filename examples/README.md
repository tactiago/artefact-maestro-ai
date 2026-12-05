# Example conversations

The brief requires **3–5 real transcripts** produced by running the agent against a live LLM.

This environment did not have `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENROUTER_API_KEY`, or `OPENAI_API_KEY`, so **no `*.md` conversation files are checked in yet**.

## Generate real transcripts

1. Copy `.env.example` to `.env` and set a provider key (default: Gemini).
2. Run:

```bash
make record-examples
# or: python3 -m emporio.record_examples
```

That writes one markdown file per scenario under `examples/` (six prompts covering catalog, policies, order lookup, and out-of-scope).

## Deterministic tool traces (no LLM)

Under `tool_traces/`, JSON files show **which tools would run** and their **exact tool outputs** for each prompt. These prove DATA vs POLICY routing without fabricating assistant natural language.

```bash
python3 -m emporio.record_examples  # always refreshes tool_traces/
```