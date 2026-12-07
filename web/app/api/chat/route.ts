import { streamPythonChat, type ChatTurn } from "@/lib/python-chat";
import { loadRepoEnv } from "@/lib/repo-env";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MAX_MESSAGE = 4000;

type Body = {
  message?: string;
  history?: ChatTurn[];
  memory?: unknown;
};

function sse(encoder: TextEncoder, payload: unknown): Uint8Array {
  return encoder.encode(`data: ${JSON.stringify(payload)}\n\n`);
}

export async function POST(request: Request) {
  loadRepoEnv();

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
  if (message.length > MAX_MESSAGE) {
    return Response.json(
      { ok: false, error: "A mensagem passa de 4.000 caracteres." },
      { status: 400 },
    );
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

  const history = Array.isArray(body.history)
    ? body.history.filter(
        (turn): turn is ChatTurn =>
          Boolean(turn) &&
          typeof turn.user === "string" &&
          typeof turn.assistant === "string",
      )
    : [];

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      const send = (payload: unknown) => controller.enqueue(sse(encoder, payload));
      try {
        for await (const event of streamPythonChat(
          { message, history, memory: body.memory ?? null },
          request.signal,
        )) {
          if (request.signal.aborted) break;
          if (event.type === "status") {
            send({ type: "status", text: event.text });
          } else if (event.ok) {
            send({ type: "reply", text: event.reply, memory: event.memory ?? null });
          } else {
            send({ type: "error", error: event.error });
          }
        }
      } catch (err) {
        if (!request.signal.aborted) {
          const detail = err instanceof Error ? err.message : "Falha no atendimento";
          send({ type: "error", error: detail });
        }
      } finally {
        controller.close();
      }
    },
  });

  return new Response(stream, {
    headers: {
      "content-type": "text/event-stream; charset=utf-8",
      "cache-control": "private, no-cache, no-transform",
      "x-accel-buffering": "no",
    },
  });
}
