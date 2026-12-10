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
| `EMPORIO_REFERENCE_DATE` | Catalog/promo “today” for tools (default `2026-02-25`) |
| `EMPORIO_REFERENCE_DATETIME` | Clock for “loja aberta agora?” in answers (default `2026-02-25T14:30:00-04:00`, Campo Grande) |

Official orders span Oct 2025–Mar 2026. The default reference instant (25 Feb 2026) keeps return windows, shipped orders, and active promotions aligned with the case scenarios.

### Data and policies (official v2)

After Artefact sent the official CSVs and `políticas_da_loja.pdf` on 10 Dec 2026, the repo was migrated from the synthetic catalog used in the 7 Dec delivery (`a6ed732`).

| File | Role |
| --- | --- |
| `data/products.csv`, `categories.csv` | Catalog (numeric `product_id` → SKU in tools) |
| `data/customers.csv` | No CPF — verify orders with **e-mail or phone** |
| `data/orders.csv`, `order_items.csv` | Headers + line items, tracking codes, `estimated_delivery` |
| `data/promotions.csv` | One row per product; **`is_active`** flag (no date range) |
| `data/politicas_da_loja.md` | Markdown derived from the official manual (v2.1) for lexical search |

**Assumptions documented in code/docs:**

- Reference clock defaults to **2026-02-25 14:30** Campo Grande (override with env vars above).
- The manual lists two WhatsApp numbers: cover **(67) 3341-4444** vs section 7 **(67) 3321-4500**. Hand-off text and the policy markdown use **3341-4444** for the main line; section 7’s dedicated WhatsApp is noted in the policy file.
- The store sells **instruments only** (no accessories); tools and prompts redirect accessory requests.
- PIX **5%** does not stack on promotional prices; promotions are not combinable.

### Production (Vercel)

One project, two services, one hostname.

| Request | Service | What runs |
| --- | --- | --- |
| `/` and the panel | `web` | Next.js |
| `/api/*` | `agent` | FastAPI (`server.py`) calling the same Python agent |

`GEMINI_API_KEY` is a project environment variable. It is not in the repo. A push to `main` deploys again.

`GET /api/health` returns `{"ok": true}` when the catalog file is in the function. It does not call a model.

The panel is open on purpose. The Vercel Firewall allows 30 posts to `/api/chat` per 10 minutes per real client IP, then pauses that IP for one hour. The API applies the same burst, plus 80 messages a day on the warm instance, and refuses a call whose origin is not this host. A script can still pretend to be the panel. The firewall counts the real IP. The spend cap on the Gemini key, set in Google AI Studio, is the limit that still holds after that.

## Example conversations

`make record-examples` writes the transcripts (see `emporio/record_examples.py` for the five scenario scripts). Assistant text is not hand-edited. After the official-data migration, re-record with `GEMINI_API_KEY` set; see `examples/README.md` for the scenario list. Offline router JSON lives in `tests/fixtures/router_traces/` and is not a substitute for a live trace.

## How a turn works

```mermaid
flowchart LR
  U[Customer pt-BR] --> G{Injection pre-check}
  G -->|prompt attack| R[Refusal + handoff hint]
  G -->|ok| M[Session memory]
  M --> C[Revalidate catalog + insert context]
  C --> LLM[Gemini / OpenRouter / OpenAI]
  LLM -->|tool calls| T[Tool executor]
  T --> D[(Official CSVs\norders / promos)]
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

**Orders are verified, not enumerated** (e-mail or phone; no CPF in official customers).

**Official Artefact data only** in `data/`, prompts, tests, and eval — synthetic catalog and policies were removed in the Dec 2026 v2 migration.

## Known limitations and next steps

- No persisted chat beyond session memory in the browser; no CRM or ticket system beyond `escalate_to_human` JSON.
- Policy retrieval is lexical, not semantic; one markdown file only.
- Live quality depends on the configured model; live eval must be re-run when the model or prompt changes.
- Catalog data is static CSV; production would sync from the shop system and keep tools as the only price surface.
- With more time: OpenTelemetry on tool latency/errors, scheduled live eval, richer return workflow tied to order channel in data, and semantic policy search when the doc grows.

## How this was built with Cursor

The architecture and the review of the choices above are Tiago's. Cursor, in agent mode, wrote the code, ran the tests, and checked the panel in a browser. Commits on `main` carry a Cursor co-author line. The product model is Gemini. Cursor's own models are what wrote the repository.

The loop was the same each time.

1. Tiago named the constraint. A later turn had to stay on the product already in focus. OpenRouter was not a second runtime. The composer had to keep the caret. The public panel had to stay open without burning the key. A catalog question had to call `search_products` before naming a price.
2. Cursor read the module it was about to change, then the skill for that kind of change, then the current docs when a library or a host was involved.
3. The change landed in a small commit, with a test or with a pass through the panel. Example prose is only accepted from `make record-examples`. Hand-edited demo replies were rejected.
4. Tiago kept or cut the decision. Failing live scenarios, including a catalog answer that skipped the search, went back to Cursor to fix.

Skills that shaped the work: craft, including setup, system, states, and critique, for the panel. Web design guidelines for focus, contrast, and reduced motion. Impeccable for the motion and the finish. ThinkUI before looking outside the repo for a chat composer. Context engineering, systematic debugging, and the test and verification skills for the memory bug and for Gemini dropping thought signatures on a tool call. The Vercel deploy notes were read before the project was created. The AI SDK skill was read to separate that TypeScript library from OpenRouter.

MCP servers that were actually called:

| Server | What it was used for |
| --- | --- |
| Vercel | Current docs, then the project, the key as an environment variable, the deploy, and the firewall rule |
| Context7 | Vercel service runtime, what OpenRouter does and does not do, and Gemini thought signatures on the OpenAI-compatible endpoint |
| ThinkUI | One reference for a focused composer and a visible tool status. A fictional example came back. It was adapted, not copied |
| Motion | The ease curve for the arriving message |

Cursor's browser tools clicked through the panel, locally and on the production URL, before a UI change was called done. The Gemini key never entered the repository. The spend cap on that key was set in Google AI Studio.

## Layout

`emporio/` agent, tools, memory, guardrails · `data/` official CSVs and policies · `docs/submission-source.md` · `server.py` production API · `web/` panel · `eval/` · `examples/` · `tests/` · `Makefile`