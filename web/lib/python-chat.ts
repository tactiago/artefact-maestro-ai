import { spawn } from "node:child_process";
import path from "node:path";

const REPO_ROOT = path.join(process.cwd(), "..");

export type ChatTurn = { user: string; assistant: string };

export type SessionMemory = {
  focus_sku: string | null;
  products: Array<{
    sku: string;
    name: string;
    brand: string;
    category: string;
    price_brl: number;
    stock_qty: number;
  }>;
};

export type ChatRequest = {
  message: string;
  history: ChatTurn[];
  memory?: unknown;
};

export type PythonEvent =
  | { type: "status"; text: string }
  | { type: "result"; ok: true; reply: string; memory?: SessionMemory | null }
  | { type: "result"; ok: false; error: string };

function parseEvent(line: string): PythonEvent | null {
  let data: unknown;
  try {
    data = JSON.parse(line);
  } catch {
    return null;
  }
  if (!data || typeof data !== "object") return null;
  const event = data as {
    type?: string;
    text?: string;
    ok?: boolean;
    reply?: string;
    error?: string;
    memory?: SessionMemory | null;
  };
  if (event.type === "status" && typeof event.text === "string") {
    return { type: "status", text: event.text };
  }
  if (event.type === "result" && event.ok === true && typeof event.reply === "string") {
    return { type: "result", ok: true, reply: event.reply, memory: event.memory ?? null };
  }
  if (event.type === "result" && event.ok === false) {
    return {
      type: "result",
      ok: false,
      error: typeof event.error === "string" ? event.error : "Falha no atendimento",
    };
  }
  return null;
}

export async function* streamPythonChat(
  payload: ChatRequest,
  signal?: AbortSignal,
): AsyncGenerator<PythonEvent> {
  const child = spawn("python3", ["-m", "emporio.json_chat"], {
    cwd: REPO_ROOT,
    env: {
      ...process.env,
      PYTHONPATH: REPO_ROOT,
      PYTHONUNBUFFERED: "1",
    },
    stdio: ["pipe", "pipe", "pipe"],
  });

  const onAbort = () => {
    child.kill("SIGTERM");
  };
  if (signal) {
    if (signal.aborted) onAbort();
    else signal.addEventListener("abort", onAbort, { once: true });
  }

  const closed = new Promise<number>((resolve, reject) => {
    child.on("error", reject);
    child.on("close", (code) => resolve(code ?? 1));
  });

  let stderr = "";
  child.stderr?.setEncoding("utf8");
  child.stderr?.on("data", (chunk: string) => {
    stderr += chunk;
  });

  child.stdin?.on("error", () => {});
  child.stdout?.on("error", () => {});
  child.stderr?.on("error", () => {});
  child.stdin?.write(JSON.stringify({ ...payload, stream: true }));
  child.stdin?.end();

  child.stdout?.setEncoding("utf8");
  let buffer = "";
  let sawResult = false;
  try {
    for await (const chunk of child.stdout ?? []) {
      buffer += chunk;
      let nl = buffer.indexOf("\n");
      while (nl >= 0) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        nl = buffer.indexOf("\n");
        if (!line) continue;
        const event = parseEvent(line);
        if (!event) continue;
        if (event.type === "result") sawResult = true;
        yield event;
      }
    }
  } finally {
    signal?.removeEventListener("abort", onAbort);
  }

  const code = await closed;
  if (!sawResult) {
    const detail = stderr.trim() || `Python exited with code ${code}`;
    yield { type: "result", ok: false, error: detail };
  }
}
