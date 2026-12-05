# Empório da Música — Customer Service Agent

**Author:** Tiago Cardoso · Artefact Senior AI Engineer take-home

CLI agent for a fictional instrument store in Campo Grande/MS. Answers customers in **pt-BR**; this README is **English** (submission language).

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env          # GEMINI_API_KEY (default) or OpenRouter / OpenAI
make chat                     # interactive session (in-memory history)
make test && make eval
make record-examples          # requires API key → examples/*.md
```

**Live web chat** (Cursor **publish-app** → `web/` folder):

```bash
pip install -e .              # Python agent + data
cd web && npm install && npm run dev   # http://127.0.0.1:43123
```

Set `GEMINI_API_KEY` locally and as an **app secret** when you publish.

## Architecture

```mermaid
flowchart LR
  U[Customer pt-BR] --> G{Injection pre-check}
  G -->|prompt attack| R[Refusal + handoff hint]
  G -->|ok| LLM[Gemini / OpenRouter / OpenAI]
  LLM -->|tool calls| T[Tool executor]
  T --> D[(CSV catalog\norders / promos)]
  T --> P[Policy sections\nlexical search]
  LLM -->|final text| V[Price claim check]
  V --> U
  T --> H[escalate_to_human]
```

| Layer | Role |
|--------|------|
| **LLM + system prompt** | Persona, scope, when to call tools, human hand-off |
| **Tools (DATA)** | Exact price/stock/search, verified order lookup |
| **Tools (POLICY)** | `search_store_policies` on markdown |
| **Guardrails** | High-confidence injection patterns only; price text vs tool outputs; order verification without enumeration |

**Guardrails trade-off:** Off-topic questions are **not** blocked by keyword lists (too many false positives in pt-BR). Scope is handled by the prompt + model; pre-check only stops obvious prompt-injection templates.

## Key decisions & trade-offs

| Topic | Choice |
|--------|--------|
| **Tool-calling vs RAG-on-CSV** | Filters and equality on prices/stock need **exact** tabular queries, not embeddings. RAG would blur SKUs and invite wrong prices. |
| **No LangChain** | `openai` SDK + small modules = readable review surface, fewer moving parts. |
| **Gemini 2.5 Flash (default)** | Fast/cheap, Google OpenAI-compatible endpoint, fits brief providers. |
| **Lexical policy retrieval** | Policies doc is small; fuzzy section match is enough. **Switch to embeddings** when docs grow, get frequent updates, or need multilingual chunks. |

## Assumptions

- Official `data/*.csv` and PDF were **not provided** → **synthetic but coherent** dataset in `data/` (documented; drop-in replacement via schema aliases).
- Agent speaks **pt-BR**; docs **English** for recruiters.
- **Scope:** one CLI slice for the deadline — no WhatsApp, no persisted multi-user sessions.

## Evaluation

| Suite | Command | What it measures |
|--------|---------|------------------|
| **Unit tests** | `make test` | Loaders, tools (incl. bad args), policy search, injection false positives, price post-check |
| **Routing eval** | `make eval` (offline) | Heuristic tool routing vs YAML scenarios (DATA vs POLICY, order leak check) |
| **Preflight eval** | `make eval` | Injection templates refused without LLM |
| **Live eval** | `make eval` + API key | Full agent turns (tone/scope with real model); writes `eval/results/latest.json` with model name |

## Production roadmap

- **Observability:** OpenTelemetry traces (LLM latency, tool errors, session id).
- **CI:** routing eval always; live eval on scheduled key; LLM-as-judge for pt-BR tone and tool-use.
- **Channels:** WhatsApp Business API with same tool layer.
- **Catalog:** sync from ERP → SQLite + nightly validation; keep tools as the only price surface.
- **Cost/latency:** cache policy sections; flash model for L1, upgrade path for disputes.

## Example conversations

`examples/tool_traces/` — deterministic tool I/O (no fabricated prose).  
`examples/*.md` — run `make record-examples` with an API key (timestamp + model in header).

## How I used Cursor

Built with **Cursor** cloud agents, **skills**, **MCPs**, and frontier models. **Tiago Cardoso** wrote the architecture/spec and reviewed decisions; agents implemented, tested, and iterated. Spec-first, agent-implemented, human-reviewed — not a blind paste.

## Layout

`emporio/` · `data/` · `eval/` · `examples/` · `tests/` · `Makefile` · `.env.example`