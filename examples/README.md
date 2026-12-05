# Examples

## Live conversations (`*.md`)

```bash
cp .env.example .env   # set GEMINI_API_KEY
make record-examples
```

Writes **6** markdown transcripts with **UTC timestamp** and **model name** in each file. Exits **code 1** with a clear error if no API key is set (tool traces are still refreshed).

## Tool traces (`tool_traces/*.json`)

Deterministic routing + tool JSON output without LLM prose — useful for reviewers without API access.