# Empório da Música

**Tiago Cardoso** · Artefact Senior AI Engineer take-home

Customer-service agent for a fictional instrument shop in Campo Grande, MS. It answers in Brazilian Portuguese. Prices, stock, promotions, and order status come from the store's tables. Policies come from the store's own text. The model does not invent a price.

A reviewer should open the **web panel**. The same agent also runs in the terminal. This README is in English.

## Web panel

Production: [https://artefact-maestro-ai.vercel.app](https://artefact-maestro-ai.vercel.app)

Ask it for a guitar under R$ 1.000, the store address, or how a return works. A question outside the shop is refused. An order is described only after the id and a matching customer detail check out. It does not list someone else's order.

## Run it

### Web, on your machine

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env          # set GEMINI_API_KEY
cd web && npm install && npm run dev
```

Open http://127.0.0.1:43123

The Next server reads `.env` from the repo root. Each message starts one Python process (`python -m emporio.json_chat`) and streams the result back.

### Terminal

```bash
source .venv/bin/activate
make chat
```

History stays in that process. Leave the session and it is gone.

### Tests and eval

```bash
source .venv/bin/activate
make test
make eval
make record-examples   # needs GEMINI_API_KEY — rewrites examples/*.md from live runs
```

`make` calls `python3`, not `python`. On macOS the short name is often missing, and `pytest` is not on the path until the virtualenv exists. `python3 -m pytest` is what `make test` runs.

| Command | What it measures | Needs a key |
| --- | --- | --- |
| `make test` | Loaders, tools, policy search, injection, price check, session memory, catalog intent | No |
| `make eval` | Routing: offline `route_tools_for_message` expectations | No |
| `make eval` | Preflight: injection templates refused before any model call | No |
| `make eval` | Live: full turns; checks **tool names from the real message history** and **phrases in the reply** | Yes |

Without a key, live eval is skipped (exit 0 if routing + preflight pass). Results go to `eval/results/latest.json`.

**Live eval (honest):** After strengthening checks (7 Dec 2026), a passing live run must call the expected tools (e.g. `search_products` for “violões até R$1000”) and include factual substrings in the reply (prices, address, order status). Re-run `make eval` with `GEMINI_API_KEY` set and read `eval/results/latest.json` for the current pass rate and model id. Do not trust a headline number without that file on your machine.

### Environment assumptions

| Variable | Role |
| --- | --- |
| `GEMINI_API_KEY` | Default provider (Gemini OpenAI-compatible endpoint) |
| `GEMINI_MODEL` | Default `gemini-2.5-flash` |
| `EMPORIO_REFERENCE_DATE` | Catalog/promo “today” for tools (default `2025-12-05`) |
| `EMPORIO_REFERENCE_DATETIME` | Clock for “loja aberta agora?” in answers (default `2025-12-05T14:30:00-04:00`, Campo Grande) |

Synthetic orders and promos are dated around Nov–Dec 2025; the reference date above keeps returns and promotions consistent in demos and eval.

### Production (Vercel)

One project, two services, one hostname.

| Request | Service | What runs |
| --- | --- | --- |
| `/` and the panel | `web` | Next.js |
| `/api/*` | `agent` | FastAPI (`server.py`) calling the same Python agent |

`GEMINI_API_KEY` is a project environment variable. It is not in the repo. A push to `main` deploys again.

`GET /api/health` returns `{"ok": true}` when the catalog file is in the function. It does not call a model.

## Example conversations

Five multi-turn transcripts live under `examples/` (see `examples/README.md`). They are produced only by `make record-examples` against the live model; assistant text is not hand-edited. Each turn lists **live tool calls** (name, arguments, short result summary). Offline router JSON for regression lives in `tests/fixtures/router_traces/` — not a substitute for live traces.

## How a turn works

```mermaid
flowchart LR
  U[Customer pt-BR] --> G{Injection pre-check}
  G -->|prompt attack| R[Refusal + handoff hint]
  G -->|ok| M[Session memory]
  M --> C[Revalidate catalog + insert context]
  C --> LLM[Gemini / OpenRouter / OpenAI]
  LLM -->|tool calls| T[Tool executor]
  T --> D[(CSV catalog\norders / promos)]
  T --> P[Policy sections\nlexical search]
  T --> M
  LLM -->|final text| V[Price claim check]
  V --> U
  T --> H[escalate_to_human]
```

Open catalog questions (category + price ceiling) also get a **catalog intent** path: the first turn can require `search_products`, and if the model answers with unverified prices without searching, the agent injects `search_products` before the customer sees a reply.

| Layer | Role |
| --- | --- |
| **Session memory** | SKUs already consulted, and which item is in focus. The browser sends them back. Prices in that payload are ignored |
| **Context insert** | Those SKUs are read again from the catalog. When the customer is buying, or says they already said which item, payment and delivery are inserted next to the question |
| **LLM + system prompt** | Persona, scope, when to call a tool, when to hand off. Pronouns resolve to the focused item. Policy answers avoid internal section titles |
| **Tools (data)** | Exact price, stock, search, and a verified order lookup. New hits are merged into memory |
| **Tools (policy)** | `search_store_policies` over the markdown |
| **Guardrails** | Injection patterns; price text checked against tool output and revalidated memory |

## Decisions

**Tools for numbers, search for policies.** A price or a stock count has to match the CSV exactly. The policy document is one small markdown file, so lexical section search is enough.

**No agent framework.** The loop is the OpenAI SDK plus modules: prompt, tools, memory, checks.

**Gemini's tool turns need their extra fields.** Thought signatures on `extra_content` are copied back on the assistant message.

**The price is checked after the sentence exists.** Unverified amounts are replaced; catalog intent ensures listing questions still hit `search_products` first.

**Orders are verified, not enumerated.**

**The catalog is synthetic, and labeled as such.**

## Known limitations and next steps

- No persisted chat beyond session memory in the browser; no CRM or ticket system beyond `escalate_to_human` JSON.
- Policy retrieval is lexical, not semantic; one markdown file only.
- Live quality depends on the configured model; live eval must be re-run when the model or prompt changes.
- Catalog data is static CSV; production would sync from the shop system and keep tools as the only price surface.
- With more time: OpenTelemetry on tool latency/errors, scheduled live eval, richer return workflow tied to order channel in data, and semantic policy search when the doc grows.

## Uso de assistentes de código (workflow)

This repository was built iteratively with **Cursor** (agent mode and Cloud / background agents), not by pasting one-shot answers into files.

1. **Planning and scope** — Tiago shaped architecture (tools vs policies, memory on the web tier, price guard) in `DESIGN.md` and the README; agents implemented against that contract.
2. **Implementation** — Cursor agents edited Python (`emporio/`), the Next panel (`web/`), eval, and tests in small commits. Early history on `main` is mostly agent-generated diffs reviewed by Tiago.
3. **Rules and skills** — Workspace rules (e.g. Grafana assistant) and Cursor skills for testing and debugging guided agents; MCP servers (GitHub, Vercel) were used for deployment and repo context where available.
4. **Validation loop** — `make test`, routing eval, preflight injection cases, then live eval and `make record-examples` with a real `GEMINI_API_KEY`. Example transcripts are only accepted from that recorder; Tiago rejected hand-edited “demo” replies.
5. **Review** — Tiago verified technical decisions, panel UX, and eval honesty; agents fixed regressions (e.g. catalog search vs price guard) from failing live scenarios.

Frontier models (e.g. Gemini 2.5 Flash via the configured API) power the **product** agent; Cursor’s own models power the **coding** agents that maintain this repo.

## Layout

`emporio/` agent, tools, memory, guardrails · `data/` catalog and policies · `server.py` production API · `web/` panel · `eval/` · `examples/` · `tests/` · `Makefile`