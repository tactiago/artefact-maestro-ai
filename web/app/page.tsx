"use client";

import { FormEvent, useRef, useState } from "react";

type Turn = { role: "user" | "assistant"; content: string };

const STARTER: Turn = {
  role: "assistant",
  content:
    "Olá! Sou o assistente do Empório da Música 🎸 Posso ajudar com violões, preços, estoque, políticas da loja e status de pedido. Como posso ajudar?",
};

export default function ChatPage() {
  const [turns, setTurns] = useState<Turn[]>([STARTER]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const message = input.trim();
    if (!message || loading) return;

    setError(null);
    setLoading(true);
    setInput("");
    setTurns((prev) => [...prev, { role: "user", content: message }]);

    const history = turns
      .slice(1)
      .reduce<{ user: string; assistant: string }[]>((acc, t, i, arr) => {
        if (t.role === "user") {
          const next = arr[i + 1];
          if (next?.role === "assistant") {
            acc.push({ user: t.content, assistant: next.content });
          }
        }
        return acc;
      }, []);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ message, history }),
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        throw new Error(data.error ?? "Falha no atendimento");
      }
      setTurns((prev) => [...prev, { role: "assistant", content: data.reply }]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Erro desconhecido";
      setError(msg);
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            "Tive um problema técnico agora. Tente de novo em instantes ou ligue (67) 3041-5500 ramal 2.",
        },
      ]);
    } finally {
      setLoading(false);
      queueMicrotask(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }));
    }
  }

  return (
    <main
      style={{
        maxWidth: 720,
        margin: "0 auto",
        minHeight: "100dvh",
        display: "flex",
        flexDirection: "column",
        padding: "1rem 1rem 0",
      }}
    >
      <header style={{ padding: "1rem 0 0.5rem" }}>
        <p style={{ margin: 0, fontSize: "0.75rem", letterSpacing: "0.12em", color: "var(--muted)" }}>
          CAMPO GRANDE · MS
        </p>
        <h1 style={{ margin: "0.25rem 0 0", fontSize: "1.5rem", fontWeight: 600 }}>
          Empório da Música
        </h1>
        <p style={{ margin: "0.35rem 0 0", color: "var(--muted)", fontSize: "0.95rem" }}>
          Atendimento virtual — dados e políticas oficiais da loja
        </p>
      </header>

      <section
        aria-live="polite"
        style={{
          flex: 1,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: "0.75rem",
          padding: "1rem 0",
        }}
      >
        {turns.map((t, idx) => (
          <div
            key={idx}
            style={{
              alignSelf: t.role === "user" ? "flex-end" : "flex-start",
              maxWidth: "92%",
              padding: "0.75rem 1rem",
              borderRadius: t.role === "user" ? "16px 16px 4px 16px" : "16px 16px 16px 4px",
              background: t.role === "user" ? "var(--user-bubble)" : "var(--bot-bubble)",
              border: `1px solid ${t.role === "user" ? "var(--border)" : "#3a2a1a"}`,
              whiteSpace: "pre-wrap",
              lineHeight: 1.45,
              fontSize: "0.98rem",
            }}
          >
            {t.content}
          </div>
        ))}
        {loading && (
          <p style={{ color: "var(--muted)", fontSize: "0.9rem", margin: 0 }}>Consultando a loja…</p>
        )}
        <div ref={bottomRef} />
      </section>

      {error && (
        <p role="alert" style={{ color: "#fca5a5", fontSize: "0.85rem", margin: "0 0 0.5rem" }}>
          {error}
        </p>
      )}

      <form
        onSubmit={onSubmit}
        style={{
          position: "sticky",
          bottom: 0,
          padding: "0.75rem 0 1rem",
          background: "linear-gradient(transparent, var(--bg) 30%)",
          display: "flex",
          gap: "0.5rem",
        }}
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Pergunte sobre instrumentos, preços, entregas…"
          disabled={loading}
          style={{
            flex: 1,
            borderRadius: 12,
            border: "1px solid var(--border)",
            background: "var(--panel)",
            color: "var(--text)",
            padding: "0.85rem 1rem",
          }}
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          style={{
            borderRadius: 12,
            border: "none",
            background: "linear-gradient(135deg, var(--accent), #c2410c)",
            color: "#fff",
            padding: "0 1.25rem",
            fontWeight: 600,
            cursor: loading ? "wait" : "pointer",
            opacity: loading || !input.trim() ? 0.6 : 1,
          }}
        >
          Enviar
        </button>
      </form>
    </main>
  );
}