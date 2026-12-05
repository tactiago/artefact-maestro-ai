import { spawn } from "node:child_process";
import path from "node:path";

const REPO_ROOT = path.join(process.cwd(), "..");

export type ChatTurn = { user: string; assistant: string };

export type ChatRequest = {
  message: string;
  history: ChatTurn[];
};

export type ChatResponse =
  | { ok: true; reply: string }
  | { ok: false; error: string };

export function runPythonChat(payload: ChatRequest): Promise<ChatResponse> {
  return new Promise((resolve, reject) => {
    const child = spawn("python3", ["-m", "emporio.json_chat"], {
      cwd: REPO_ROOT,
      env: {
        ...process.env,
        PYTHONPATH: REPO_ROOT,
      },
      stdio: ["pipe", "pipe", "pipe"],
    });

    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk: Buffer) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk: Buffer) => {
      stderr += chunk.toString();
    });
    child.on("error", (err) => reject(err));
    child.on("close", (code) => {
      if (code !== 0) {
        resolve({
          ok: false,
          error: stderr.trim() || `Python exited with code ${code}`,
        });
        return;
      }
      try {
        resolve(JSON.parse(stdout) as ChatResponse);
      } catch {
        resolve({ ok: false, error: "Invalid JSON from agent" });
      }
    });

    child.stdin.write(JSON.stringify(payload));
    child.stdin.end();
  });
}