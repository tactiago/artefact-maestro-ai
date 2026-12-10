# Tiago Cardoso - Senior AI Engineer

*Artefact written case · Empório da Música customer-service agent (Python)*

## 1. Links

| Public repository | [https://github.com/tactiago/artefact-maestro-ai](https://github.com/tactiago/artefact-maestro-ai) (branch `main`) |
|---|---|
| Original delivery reference | `a6ed73207fba0133c685b1227fe6a8fea8cec104` — 7 Dec 2026 (synthetic data). |
| Official data migration | 10 Dec 2026 — CSVs + `políticas_da_loja.pdf` (v2.1); see README “Data and policies (official v2)”. |
| Live review panel | [https://artefact-maestro-ai.vercel.app](https://artefact-maestro-ai.vercel.app) |
| Contact | tialmeida26@gmail.com |

## 2. What I built

A Python customer-service agent for Empório da Música, a fictional instrument shop in Campo Grande, MS. It answers in Brazilian Portuguese. Prices, stock, promotions and order status come from the **official** Artefact CSVs. Policies come from a markdown file derived from the official store manual. The model cannot invent prices: amounts in replies are checked against tool output (including PIX 5% and order totals). Questions outside the shop are refused; verified order lookup uses e-mail or phone (official customers have no CPF). The same agent runs in the terminal (`make chat`) and in a small web panel.

## 3. How to run it

```
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env            # set GEMINI_API_KEY
make chat                       # terminal
cd web && npm install && npm run dev   # panel at http://127.0.0.1:43123
make test                       # 62 unit tests, no key needed
make eval                       # routing + preflight offline; live pass needs a key
make record-examples            # re-records examples/*.md from a live model
```

Provider: Gemini by default (`gemini-2.5-flash`). OpenRouter and OpenAI remain a config change (`EMPORIO_LLM_PROVIDER`).

## 4. Technical decisions and why

| Decision | Choice and reason |
|---|---|
| Agent approach | Plain function calling (OpenAI SDK) with a short tool loop — readable modules (prompt, tools, memory, checks), no agent framework. |
| Data vs policy | Numbers from tools only; policies via lexical `search_store_policies` on one markdown manual. |
| Official data model | Products joined to `categories.csv`; orders split into `orders.csv` + `order_items.csv`; promotions per product with `is_active`; product `status` in price lookup. |
| Order verification | `get_order_status` requires order id + **e-mail or phone**; returns tracking, delivery estimate, and **regret-window** fields for CDC 7-day returns. |
| Price guard | Allows catalog prices, PIX 5% derivatives, and verified order line/total amounts from tool JSON. |
| PIX and promo prices from tools | `get_product_price` returns `pix_price_brl` (table price − 5%; not for items with an active promotion). `list_active_promotions` returns `original_price_brl`, `promotional_price_brl` and `discount_percent`, as the manual asks. |
| Human hand-off | If a reply offers to hand off to the human team for a verified order whose CDC 7-day window closed, and `escalate_to_human` was not called, the agent asks the model to call it and regenerates the reply. |
| Reference time | Default **2026-02-25 14:30** America/Campo_Grande. |
| Scope | Instruments only; Portuguese injection patterns; off-scope answers must not leak trivia. |
| Public panel | Rate limits + Gemini spend cap (unchanged from v1 delivery). |

## 5. Tests and evaluation

| Suite | Result (official data, 10 Dec 2026) |
|---|---|
| `make test` | **62/62 passed** |
| `make eval` routing | **7/7** |
| `make eval` preflight (injection) | **1/1** |
| `make eval` live (`gemini-2.5-flash`) | **7/7** (requires `GEMINI_API_KEY`) |

Live output is written to `eval/results/latest.json` (gitignored).

## 6. Example conversations

Five multi-turn files in `examples/` were **recorded live** with `make record-examples` on the official data (10 Dec 2026, `gemini-2.5-flash`). Scenarios: violões até R$ 1.000 and Takamine GD20; arrependimento on order **7**; pedido **8** verification; off-scope/injection/handoff; Giannini GF-3D out of stock plus active promotions. Assistant text was not hand-edited.

## 7. Assumptions

- **7 Dec 2026** delivery used synthetic data; **10 Dec 2026** Artefact package replaced it.
- **WhatsApp / phone:** hand-off uses **(67) 3341-4444**; section 7 WhatsApp **3321-4500** documented in `data/politicas_da_loja.md`.
- **Reference date** 2026-02-25 for demos/eval.
- Agent replies in Brazilian Portuguese; README and this document in English.

## 8. Known limitations

- No WhatsApp channel wired in code; no persisted chat beyond browser session memory.
- Lexical policy search; live eval should be re-run after model or prompt changes.

## 9. Use of AI coding assistants

Architecture and review are mine. **Cursor** implemented migration, fixes, tests, and docs; commits may carry a Cursor co-author line. Example prose only from `make record-examples`.

---

*Grounded in the public repository after the official-data migration and live re-record (10 Dec 2026).*