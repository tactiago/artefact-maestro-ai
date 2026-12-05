import { runPythonChat } from "@/lib/python-chat";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Body = {
  message?: string;
  history?: { user: string; assistant: string }[];
};

export async function POST(request: Request) {
  let body: Body;
  try {
    body = await request.json();
  } catch {
    return Response.json({ ok: false, error: "Invalid JSON body" }, { status: 400 });
  }

  const message = (body.message ?? "").trim();
  if (!message) {
    return Response.json({ ok: false, error: "message is required" }, { status: 400 });
  }

  if (!process.env.GEMINI_API_KEY && !process.env.OPENROUTER_API_KEY && !process.env.OPENAI_API_KEY) {
    return Response.json(
      {
        ok: false,
        error:
          "No LLM API key on the server. Add GEMINI_API_KEY (or OpenRouter/OpenAI) as an app secret before publishing.",
      },
      { status: 503 },
    );
  }

  const history = Array.isArray(body.history) ? body.history : [];
  const result = await runPythonChat({ message, history });

  if (!result.ok) {
    const status = result.error.includes("API key") ? 503 : 500;
    return Response.json(result, { status });
  }

  return Response.json(result, {
    headers: { "cache-control": "private, no-store" },
  });
}