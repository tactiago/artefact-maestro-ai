# Empório da Música — Customer Service Agent

**Author:** Tiago Cardoso  
**Context:** Artefact Brazil — Senior AI Engineer take-home (fictional musical instrument store in Campo Grande, MS).

Python conversational agent that answers in **Brazilian Portuguese (pt-BR)** for customers, while this README is in **English** (recruiter communication language per submission instructions).

## Synthetic data assumption

The challenge referenced `data/*.csv` and `políticas_da_loja.pdf`, but **those files were not provided**. This repository ships a **coherent synthetic dataset** under `data/` (~40 products including Takamine GD20 and several in-stock violões under R$ 1,000, customers, orders, promotions) plus `data/politicas_da_loja.md`. Loaders use a **schema alias layer** (`emporio/data/schema.py`) and normalization (`cleaning.py`) so official files can replace the CSVs with minimal changes.

## Quick start

**Requirements:** Python 3.11+

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # add GEMINI_API_KEY (or OpenRouter / OpenAI)
make chat              # interactive CLI (session history in memory)
```

Other commands:

```bash
make test              # pytest
make eval              # routing eval (live LLM eval if API key present)
make record-examples   # writes examples/*.md when API key is set
```

## Architecture (high level)

- **Single tool-calling agent** (OpenAI-compatible chat completions API) with a fixed system prompt and up to 5 tool rounds per turn.
- **DATA path:** structured tools over validated **pandas** DataFrames — exact filters for price, stock, SKU, order verification. No RAG on CSVs (vector search is a poor fit for precise inventory and would risk hallucinated prices).
- **POLICY path:** `search_store_policies` uses **lexical fuzzy match** on markdown sections (small doc; citations include section title). Could swap for embeddings later; not needed at this size.
- **Guardrails:** pre-flight scope check, injection heuristics, mandatory tools for prices/stock/orders, order lookup requires CPF last digits or email, polite refusal + human hand-off for off-topic requests.

```
User (pt-BR) → guardrails → LLM (Gemini default) ⇄ tools → CSV / policies
                    ↓
              session messages (in-memory per CLI run)
```

## Design choices (justified)

| Area | Choice | Why |
|------|--------|-----|
| Framework | **Plain `openai` SDK**, no LangChain/LlamaIndex | Smallest dependency surface; native tool calling; easy to read in a review |
| LLM | **Provider-agnostic**; default **Gemini 2.5 Flash** via Google’s OpenAI-compatible endpoint | Meets brief (Gemini/OpenRouter/OpenAI), cost/latency friendly, free tier for demos |
| Retrieval | Tools for data; light lexical retrieval for policies | Separates **exact** vs **narrative** knowledge; reduces hallucination risk on prices |
| Interface | **CLI chat** | Simplest end-to-end demo; history kept in `ChatAgent.messages` for the session |
| Quality | **pytest** + **YAML eval** (`eval/scenarios.yaml`) | Routing checks run offline; live eval optional with API key |

## Environment variables

See `.env.example`. Set `EMPORIO_LLM_PROVIDER` to `gemini` (default), `openrouter`, or `openai`.

## Example conversations

Real LLM transcripts belong in `examples/*.md`. **They are not committed yet** — generate them with an API key:

```bash
make record-examples
```

See `examples/README.md`. Deterministic **tool-only traces** live in `examples/tool_traces/` (no fabricated assistant prose).

## Known limitations

- In-memory history only (no persisted sessions or multi-user auth).
- Portuguese intent routing in eval uses simple heuristics (`route_tools_for_message`); production would rely on the LLM or a small classifier.
- Synthetic orders are single-line; real ERP data may be multi-item.
- No Streamlit/FastAPI UI (CLI kept minimal on purpose).

## With more time

- Persist sessions (Redis/SQLite), structured logging, and PII redaction in logs.
- Human escalation tool that emits a ticket payload.
- Stronger eval: LLM-as-judge on pt-BR tone + mandatory tool-use constraints.
- Optional SQLite mirror for SQL-style analytics queries.
- Generate `políticas_da_loja.pdf` from markdown for parity with the original brief filename.

## Use of coding assistants

Built with **Cursor** (cloud agents, skills, MCP integrations, and frontier models). **Tiago Cardoso** specified architecture, acceptance criteria, and trade-offs; Cursor agents implemented, tested, and iterated on the codebase. This matches an honest senior workflow: tight problem framing plus automated implementation, with human review of design and docs.

## Repository layout

```
emporio/           # agent, LLM client, tools, CLI, data loaders
data/              # synthetic CSV + policies markdown
eval/              # scenarios.yaml + run_eval.py
examples/          # tool_traces/ (+ generated *.md with API key)
tests/             # pytest
scripts/           # optional synthetic data regeneration
```

## License

Submission sample for hiring evaluation only.