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

A Python customer-service agent for Empório da Música, a fictional instrument shop in Campo Grande, MS. It answers in Brazilian Portuguese. Prices, stock, promotions and order status come from the **official** Artefact CSVs. Policies come from a markdown file derived from the official store manual. The model cannot invent prices: amounts in replies are checked against tool output. Questions outside the shop are refused; verified order lookup uses e-mail or phone (official customers have no CPF). The same agent runs in the terminal (`make chat`) and in a small web panel.

## 3. How to run it

```
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env            # set GEMINI_API_KEY
make chat                       # terminal
cd web && npm install && npm run dev   # panel at http://127.0.0.1:43123
make test                       # unit tests, no key needed
make eval                       # routing + preflight offline; live pass needs a key
make record-examples            # re-records examples/*.md from a live model
```

Provider: Gemini by default (`gemini-2.5-flash`). OpenRouter and OpenAI remain a config change (`EMPORIO_LLM_PROVIDER`).

## 4. Technical decisions and why

| Decision | Choice and reason |
|---|---|
| Agent approach | Plain function calling (OpenAI SDK) with a short tool loop — readable modules (prompt, tools, memory, checks), no agent framework. |
| Data vs policy | Numbers from tools only; policies via lexical `search_store_policies` on one markdown manual. |
| Official data model | Products joined to `categories.csv`; orders split into `orders.csv` + `order_items.csv`; promotions per product with `is_active`; product `status` (active / discontinued / coming_soon) exposed in price lookup. |
| Order verification | `get_order_status` requires order id + **e-mail or phone**; no enumeration on failed verification. Returns tracking code and estimated delivery when present. |
| Reference time | Default **2026-02-25 14:30** America/Campo_Grande (`EMPORIO_REFERENCE_DATE` / `EMPORIO_REFERENCE_DATETIME`) aligned with official order timeline. |
| Scope | Instruments only — official manual says no accessories; prompt and search reject accessory category requests. |
| Promotions vs PIX | Prompt states PIX 5% does not apply on promotional prices; non-cumulative promos. |
| Guardrails | Injection pre-check; post-hoc price check; catalog intent forces `search_products` on open listings. |
| Public panel | Rate limits + Gemini spend cap (unchanged from v1 delivery). |

## 5. Tests and evaluation

`make test` — 52 tests covering loaders, tools (official SKUs, `is_active` promos, order 8 shipped), policies, memory, catalog intent, guardrails. **All passed** on the migration branch.

`make eval` — routing **7/7** and preflight injection **1/1** without an API key. Live full-turn eval requires `GEMINI_API_KEY` and writes `eval/results/latest.json` (gitignored).

## 6. Example conversations

Five multi-turn scripts are defined in `emporio/record_examples.py` (violões até R$ 1.000 + Takamine GD20, arrependimento on order **7**, pedido **8** verification, off-scope/handoff, Giannini GF-3D out of stock + promos). **Re-recording:** run `make record-examples` with a live key. Earlier transcripts (7 Dec 2026) referred to synthetic ORD-500x data and were removed during the official-data migration; see `examples/README.md`.

## 7. Assumptions

- The **7 Dec 2026** delivery used synthetic data because the official files were missing from the first e-mail. The **10 Dec 2026** Artefact package replaced them; this repo version uses only those official files.
- **WhatsApp / phone:** manual cover **(67) 3341-4444** vs section 7 channel **(67) 3321-4500** — hand-off and policy markdown use 3341-4444; the conflict is documented in `data/politicas_da_loja.md`.
- **Reference date** 2026-02-25 for demos/eval (orders through Mar 2026 in CSV).
- Agent replies in Brazilian Portuguese; README and this document in English per process e-mail.

## 8. Known limitations and what I would do with more time

- No WhatsApp channel wired in code (policies describe the flow); no persisted chat beyond browser session memory.
- Policy search remains lexical; semantic retrieval if the manual grows.
- Live eval should be re-run after prompt or model changes.
- Next: sync catalog from the shop system, scheduled live eval, richer returns using `estimated_delivery` as receipt proxy.

## 9. Use of AI coding assistants

The architecture and review of choices are mine. **Cursor** in agent mode implemented the v2 data migration, tests, and docs, with skills and MCPs as recorded in the README (craft, Vercel, Context7, systematic debugging, verification). Commits carry a Cursor co-author line. Example prose is accepted only from `make record-examples`.

| MCP / skill | Use |
|---|---|
| Vercel | Deploy, env vars, firewall |
| Context7 | Gemini thought signatures, runtime notes |
| Craft / ThinkUI / Motion | Web panel UX |

The Gemini key is never in the repository.

---

*Facts grounded in this repository after the official-data migration (10 Dec 2026). Original delivery hash `a6ed732` remains the historical reference only.*