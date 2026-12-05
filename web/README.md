# Empório da Música — Web chat

Next.js UI that calls the Python agent via `POST /api/chat` (same tools, guardrails, and persona as the CLI).

## Local dev (from `web/`)

```bash
npm install
# In repo root: pip install -e .
export GEMINI_API_KEY=...
npm run dev
```

Open http://127.0.0.1:43123

## Publish with Cursor

In Cursor IDE, run **`publish-app`** on the **`web`** folder (or repo root if your tray detects the Next app). Set **`GEMINI_API_KEY`** as an app secret before going live.