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
```

`make` calls `python3`, not `python`. On macOS the short name is often missing, and `pytest` is not on the path until the virtualenv exists. `python3 -m pytest` is what `make test` runs.

| Command | What it measures | Needs a key |
| --- | --- | --- |
| `make test` | Loaders, tool arguments, policy search, injection false positives, price check, session memory | No |
| `make eval` | Offline: which tool the router would call, and whether an order reply leaks | No |
| `make eval` | Preflight: injection templates refused before any model call | No |
| `make eval` | Live: full turns with the configured model. Writes `eval/results/latest.json` | Yes |

Without a key, the live pass is skipped and the command can still succeed. A full run on 7 Dec 2026, model `gemini-2.5-flash`, was 7/7 routing, 1/1 preflight, 7/7 live.

`make record-examples` rewrites `examples/*.md` from a live model. The header carries the time and the model name. `examples/tool_traces/` is not that prose. It is the offline router's tool list for the same questions. `06_fora_de_escopo_tools.json` is `[]` on purpose: "capital of France" and "lasagna" match no store tool, so the router calls nothing. The live reply is still a refusal. The empty file is the trace, not a missing transcript.

### Production (Vercel)

One project, two services, one hostname.

| Request | Service | What runs |
| --- | --- | --- |
| `/` and the panel | `web` | Next.js |
| `/api/*` | `agent` | FastAPI (`server.py`) calling the same Python agent |

Vercel's Node runtime cannot start this Python package, so production does not shell out. Local `npm run dev` still does. The browser always posts to `/api/chat` and reads a stream: the tool status first, then the checked reply.

`GEMINI_API_KEY` is a project environment variable. It is not in the repo. Optional: `EMPORIO_LLM_PROVIDER` (`gemini` by default), `OPENROUTER_API_KEY`, `OPENAI_API_KEY`. A push to `main` deploys again.

`GET /api/health` returns `{"ok": true}` when the catalog file is in the function. It does not call a model.

The public panel is open on purpose, so the key is not protected by a login. Three limits keep a review comfortable and a script expensive to run:

| Limit | Where | What a reviewer feels |
| --- | --- | --- |
| 30 messages / 10 min per IP, then a one-hour pause | Vercel Firewall, in front of the app | Nothing, unless someone is sending a message every few seconds |
| 30 / 10 min and 80 / day per IP | The API, before it calls the model | The same pause, with a sentence in the chat. The daily count lives in that instance, so it is a brake, not a global ledger |
| Output cap and a short history | The model call | A catalog answer still fits. A request for a long essay does not. Only the last 8 turns are sent |

A page on another site cannot call the API: the browser marks that as cross-site, and production requires the request origin to be this host. A script can still pretend. The firewall counts the real client IP, not a header the script invents.

The limit that still holds if all of the above is bypassed is the provider quota. Set a daily request cap, or a low spend cap, on this key in Google AI Studio. That refusal does not depend on this repository.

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

| Layer | Role |
| --- | --- |
| **Session memory** | SKUs already consulted, and which item is in focus. The browser sends them back. Prices in that payload are ignored |
| **Context insert** | Those SKUs are read again from the catalog. When the customer is buying, or says they already said which item, payment and delivery are inserted next to the question |
| **LLM + system prompt** | Persona, scope, when to call a tool, when to hand off. Pronouns resolve to the focused item |
| **Tools (data)** | Exact price, stock, search, and a verified order lookup. New hits are merged into memory |
| **Tools (policy)** | `search_store_policies` over the markdown |
| **Guardrails** | High-confidence injection patterns only. Price text checked against tool output and revalidated memory. Orders are not enumerated |

## Decisions

**Tools for numbers, search for policies.** A price or a stock count has to match the CSV exactly. Embeddings blur SKUs and are a bad place to read a price. The policy document is one small markdown file, so a lexical match on the section is enough. Embeddings become worth it when that document grows, changes often, or has to be retrieved across languages.

**No agent framework.** The loop is the OpenAI SDK plus a few modules: prompt, tools, memory, checks. LangChain, and the Vercel AI SDK, would hide that loop. The AI SDK is a TypeScript library for streaming and tool loops. This agent is Python. OpenRouter is not that library. It is an OpenAI-compatible gateway: one key, one bill, and a model id you can swap. It does not make the service more reliable. The request gains a hop, and the retry only covers timeout and 429/5xx of the provider already called. It does not fail over to a second host. The default is Gemini, called directly, for that reason. OpenRouter and OpenAI stay as a config change (`EMPORIO_LLM_PROVIDER`), not as a second stack.

**Gemini's tool turns need their extra fields.** The OpenAI-compatible Gemini endpoint attaches thought signatures on `extra_content`. Dropping them makes the next tool call fail. The client copies those fields back onto the assistant message. Error bodies from that endpoint sometimes arrive as a list. The panel shows the string inside, not the raw object.

**The injection filter is narrow.** It blocks obvious prompt-injection templates before the model runs. It does not block off-topic talk with a keyword list. That list false-positives in Portuguese, including a plural such as "violões" or a sentence that only mentions a price. Scope is the system prompt. A refusal for a recipe is model behavior, checked in the live eval, not a regex.

**The price is checked after the sentence exists.** The reply may only contain amounts that a tool returned, or that session memory re-read from the catalog. Anything else is replaced before the customer sees it.

**Orders are verified, not enumerated.** `get_order_status` returns detail only when the lookup matches. A miss does not reveal whether the id exists.

**The web tier forgets the process, not the item.** Each panel message is a new process, so earlier tool results are not sitting in RAM. The browser sends back the SKUs already resolved. The server ignores any price in that payload and reads the CSV again. "Esse", "ele", and "já falei" stay on the focused item, and the model is not asked to request the SKU a second time.

**The panel is a counter, not a workspace.** The composer stays focused after Enter. Disabling the field was what moved the caret out of it. The customer sees which tool is running, then the reply, which is already price-checked. Assistant text is a small markdown subset, parsed in the client: headings, lists, bold, italic, code, quotes, and links. The store phone becomes a `tel` link. The parser does not emit raw HTML. The primary button uses dark text on the orange, because white on that orange failed WCAG AA. Reduced motion shows the whole reply at once. While a request is in flight, Stop replaces Send. Suggestions appear only before the first message.

**The catalog is synthetic, and labeled as such.** The official CSV and PDF were not in the handoff. Column names go through aliases, so a real export can replace the files without a rewrite of the tools.

**Left out on purpose.** No WhatsApp, no accounts, no persisted sessions, no vector index. If this were the real shop, the next work would be traces for model latency and tool errors, the routing eval on every change, the live eval on a schedule, and the catalog synced from the shop system with the tools kept as the only price surface.

The architecture and the review of these choices are Tiago's. Cursor implemented them and ran the iterations.

## Layout

`emporio/` agent, tools, memory, guardrails · `data/` catalog and policies · `server.py` production API · `web/` panel · `eval/` · `examples/` · `tests/` · `Makefile`
