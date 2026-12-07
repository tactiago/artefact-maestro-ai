import fs from "node:fs";
import path from "node:path";

let loaded = false;

/** Share the repo-root `.env` with the Next server. Does not override real env vars. */
export function loadRepoEnv(): void {
  if (loaded) return;
  loaded = true;

  const envPath = path.join(process.cwd(), "..", ".env");
  let text: string;
  try {
    text = fs.readFileSync(envPath, "utf8");
  } catch {
    return;
  }

  for (const rawLine of text.split("\n")) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const match = line.match(/^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/);
    if (!match) continue;
    const key = match[1];
    if (process.env[key]) continue;
    let value = match[2].trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    if (value) process.env[key] = value;
  }
}
