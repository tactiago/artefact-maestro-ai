"use client";

import {
  FormEvent,
  KeyboardEvent,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { ChatMarkdown } from "@/lib/chat-markdown-view";

type Turn = {
  id: string;
  role: "user" | "assistant";
  content: string;
  pending?: boolean;
  error?: boolean;
  interrupted?: boolean;
};

type SessionMemory = {
  focus_sku: string | null;
  products: { sku: string; name?: string; price_brl?: number }[];
};

type SseEvent =
  | { type: "status"; text: string }
  | { type: "reply"; text: string; memory?: SessionMemory | null }
  | { type: "error"; error: string };

const MAX_MESSAGE = 4000;

const GREETING: Turn = {
  id: "greeting",
  role: "assistant",
  content:
    "Olá. Posso ajudar com instrumentos, preços, estoque, políticas da loja e status de pedido.",
};

const SUGGESTIONS = [
  "Quais violões até R$ 1.000 estão em estoque?",
  "Qual o endereço e o horário da loja?",
  "Como funciona a devolução por arrependimento?",
];

function historyFrom(turns: Turn[]): { user: string; assistant: string }[] {
  const history: { user: string; assistant: string }[] = [];
  for (let i = 0; i < turns.length; i += 1) {
    const turn = turns[i];
    if (turn.role !== "user") continue;
    const next = turns[i + 1];
    if (next?.role === "assistant" && !next.pending && !next.error && next.content) {
      history.push({ user: turn.content, assistant: next.content });
    }
  }
  return history;
}

function friendlyFailure(detail: string): string {
  const clean = detail.replace(/\s+/g, " ").trim();
  const phone = "Se precisar agora, ligue (67) 3041-5500, ramal 2.";
  if (/api key/i.test(clean)) {
    return `O atendimento está sem chave de API no servidor. Configure o segredo e tente de novo. ${phone}`;
  }
  if (/failed to fetch|networkerror|load failed/i.test(clean)) {
    return `Sem conexão. Tente de novo quando a rede voltar. ${phone}`;
  }
  if (/muitas mensagens|só responde pelo painel/i.test(clean)) return clean;
  if (clean && clean.length < 180 && !/traceback|exception/i.test(clean)) {
    return clean.includes("3041") ? clean : `${clean} ${phone}`;
  }
  return `Não consegui consultar a loja. Tente de novo. ${phone}`;
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

async function readEvents(
  response: Response,
  signal: AbortSignal,
  onEvent: (event: SseEvent) => void,
): Promise<void> {
  if (!response.body) throw new Error("Resposta vazia do servidor");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (!signal.aborted) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      buffer = buffer.replace(/\r\n/g, "\n");
      let splitAt = buffer.indexOf("\n\n");
      while (splitAt >= 0) {
        const raw = buffer.slice(0, splitAt);
        buffer = buffer.slice(splitAt + 2);
        const dataLine = raw
          .split("\n")
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trim())
          .join("\n");
        if (dataLine) onEvent(JSON.parse(dataLine) as SseEvent);
        splitAt = buffer.indexOf("\n\n");
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export default function ChatPage() {
  const [turns, setTurns] = useState<Turn[]>([GREETING]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);
  const [online, setOnline] = useState(true);
  const [formError, setFormError] = useState<string | null>(null);
  const [live, setLive] = useState("");
  const [alertLive, setAlertLive] = useState("");
  const [focusNonce, setFocusNonce] = useState(0);

  const turnsRef = useRef(turns);
  const memoryRef = useRef<SessionMemory | null>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const threadRef = useRef<HTMLDivElement>(null);
  const busyRef = useRef(false);
  const abortRef = useRef<AbortController | null>(null);
  const stickRef = useRef(true);
  const pinnedTop = useRef<number | null>(null);
  const lastScrollTop = useRef(0);
  const anchoredId = useRef(GREETING.id);
  const revealTimer = useRef<number | null>(null);
  const revealId = useRef<string | null>(null);
  const fullText = useRef<string | null>(null);
  const loadingRef = useRef(false);

  const commitTurns = useCallback((next: Turn[]) => {
    turnsRef.current = next;
    setTurns(next);
  }, []);

  const updateTurn = useCallback(
    (id: string, recipe: (turn: Turn) => Turn) => {
      commitTurns(turnsRef.current.map((turn) => (turn.id === id ? recipe(turn) : turn)));
    },
    [commitTurns],
  );

  const restoreFocus = useCallback(() => {
    const field = composerRef.current;
    if (!field) return;
    const thread = threadRef.current;
    const selection = document.getSelection();
    if (
      selection &&
      !selection.isCollapsed &&
      selection.anchorNode &&
      thread?.contains(selection.anchorNode)
    ) {
      return;
    }
    if (document.activeElement === field) return;
    const start = field.selectionStart ?? field.value.length;
    const end = field.selectionEnd ?? start;
    field.focus({ preventScroll: true });
    field.setSelectionRange(start, end);
  }, []);

  const flushReveal = useCallback(() => {
    if (revealTimer.current != null) {
      window.clearInterval(revealTimer.current);
      revealTimer.current = null;
    }
    const id = revealId.current;
    const full = fullText.current;
    revealId.current = null;
    if (id && full) updateTurn(id, (turn) => ({ ...turn, content: full, pending: false }));
  }, [updateTurn]);

  const beginReveal = useCallback(
    (id: string, text: string) => {
      if (revealTimer.current != null) {
        window.clearInterval(revealTimer.current);
        revealTimer.current = null;
      }
      const full = text.trim()
        ? text
        : "Não recebi texto da loja. Tente reformular a pergunta.";
      fullText.current = full;
      revealId.current = id;
      setLive(full);
      setAlertLive("");
      const parts = [
        ...new Intl.Segmenter("pt-BR", { granularity: "grapheme" }).segment(full),
      ].map((part) => part.segment);
      if (prefersReducedMotion() || parts.length <= 16) {
        updateTurn(id, (turn) => ({ ...turn, content: full, pending: false }));
        revealId.current = null;
        return;
      }
      const step = Math.max(6, Math.ceil(parts.length / 40));
      let index = Math.min(parts.length, step);
      updateTurn(id, (turn) => ({
        ...turn,
        content: parts.slice(0, index).join(""),
        pending: index < parts.length,
      }));
      if (index >= parts.length) {
        revealId.current = null;
        return;
      }
      revealTimer.current = window.setInterval(() => {
        if (revealId.current !== id) {
          if (revealTimer.current != null) window.clearInterval(revealTimer.current);
          revealTimer.current = null;
          return;
        }
        index = Math.min(parts.length, index + step);
        const partial = parts.slice(0, index).join("");
        const done = index >= parts.length;
        updateTurn(id, (turn) => ({ ...turn, content: partial, pending: !done }));
        if (done && revealTimer.current != null) {
          window.clearInterval(revealTimer.current);
          revealTimer.current = null;
          revealId.current = null;
        }
      }, 24);
    },
    [updateTurn],
  );

  useEffect(() => {
    const fine = window.matchMedia("(pointer: fine)").matches;
    if (fine) composerRef.current?.focus({ preventScroll: true });
  }, []);

  useLayoutEffect(() => {
    if (focusNonce === 0) return;
    restoreFocus();
    const frame = requestAnimationFrame(() => restoreFocus());
    return () => cancelAnimationFrame(frame);
  }, [focusNonce, restoreFocus]);

  useLayoutEffect(() => {
    if (loadingRef.current && !loading) restoreFocus();
    loadingRef.current = loading;
  }, [loading, restoreFocus]);

  useLayoutEffect(() => {
    const field = composerRef.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${Math.min(field.scrollHeight, 144)}px`;
  }, [input]);

  const pinThread = useCallback((force = false) => {
    const thread = threadRef.current;
    if (!thread) return;
    const next = Math.max(0, thread.scrollHeight - thread.clientHeight);
    const leftOurPin = pinnedTop.current != null && Math.abs(thread.scrollTop - pinnedTop.current) > 8;
    if (!force && leftOurPin && thread.scrollTop < next - 8) {
      stickRef.current = false;
      return;
    }
    if (!force && !stickRef.current) return;
    pinnedTop.current = next;
    if (Math.abs(thread.scrollTop - next) < 2) return;
    thread.scrollTop = next;
  }, []);

  useLayoutEffect(() => {
    const latest = turns[turns.length - 1];
    let force = false;
    if (latest?.content && latest.id !== anchoredId.current) {
      anchoredId.current = latest.id;
      stickRef.current = true;
      force = true;
    }
    pinThread(force);
  }, [turns, status, slow, pinThread]);

  useEffect(() => {
    const thread = threadRef.current;
    if (!thread) return;

    const releaseIfUp = () => {
      if (thread.scrollTop > 0) stickRef.current = false;
    };
    const onWheel = (event: WheelEvent) => {
      if (event.deltaY < 0) releaseIfUp();
    };
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === "ArrowUp" || event.key === "PageUp" || event.key === "Home") releaseIfUp();
    };
    let touchY = 0;
    const onTouchStart = (event: TouchEvent) => {
      touchY = event.touches[0]?.clientY ?? 0;
    };
    const onTouchMove = (event: TouchEvent) => {
      const nextY = event.touches[0]?.clientY ?? touchY;
      if (nextY > touchY) releaseIfUp();
      touchY = nextY;
    };

    const observer = new ResizeObserver(() => pinThread());
    const watch = () => {
      observer.observe(thread);
      for (const child of thread.children) observer.observe(child);
    };
    watch();
    const mutations = new MutationObserver(watch);
    mutations.observe(thread, { childList: true });
    thread.addEventListener("wheel", onWheel, { passive: true });
    thread.addEventListener("keydown", onKey);
    thread.addEventListener("touchstart", onTouchStart, { passive: true });
    thread.addEventListener("touchmove", onTouchMove, { passive: true });

    return () => {
      observer.disconnect();
      mutations.disconnect();
      thread.removeEventListener("wheel", onWheel);
      thread.removeEventListener("keydown", onKey);
      thread.removeEventListener("touchstart", onTouchStart);
      thread.removeEventListener("touchmove", onTouchMove);
    };
  }, [pinThread]);

  useEffect(() => {
    const sync = () => setOnline(navigator.onLine);
    sync();
    window.addEventListener("online", sync);
    window.addEventListener("offline", sync);
    return () => {
      window.removeEventListener("online", sync);
      window.removeEventListener("offline", sync);
    };
  }, []);

  useEffect(() => {
    if (online) {
      setFormError((current) => (current?.startsWith("Sem conexão") ? null : current));
    }
  }, [online]);

  useEffect(() => {
    if (!loading) {
      setSlow(false);
      return;
    }
    setSlow(false);
    const id = window.setTimeout(() => setSlow(true), 2500);
    return () => window.clearTimeout(id);
  }, [loading, status]);

  useEffect(() => {
    if (loading && status) {
      setLive(slow ? `${status} Ainda trabalhando nisso…` : status);
    }
  }, [loading, status, slow]);

  useEffect(
    () => () => {
      if (revealTimer.current != null) window.clearInterval(revealTimer.current);
      abortRef.current?.abort();
    },
    [],
  );

  const failTurn = useCallback(
    (id: string, detail: string, restoreDraft: string | null) => {
      const text = friendlyFailure(detail);
      updateTurn(id, (turn) => ({ ...turn, content: text, pending: false, error: true }));
      setAlertLive(text);
      setLive("");
      if (restoreDraft) {
        setInput((current) => (current.trim() ? current : restoreDraft));
      }
    },
    [updateTurn],
  );

  const send = useCallback(
    async (raw: string) => {
      const message = raw.trim();
      if (!message || busyRef.current) return;
      if (!navigator.onLine) {
        setFormError(
          "Sem conexão. A mensagem continua no campo. Envie de novo quando a rede voltar.",
        );
        setFocusNonce((nonce) => nonce + 1);
        return;
      }

      flushReveal();
      busyRef.current = true;
      setFormError(null);
      setInput("");
      setLoading(true);
      setStatus("Pensando na sua pergunta…");
      setFocusNonce((nonce) => nonce + 1);
      stickRef.current = true;

      const history = historyFrom(turnsRef.current);
      const asstId = crypto.randomUUID();
      commitTurns([
        ...turnsRef.current,
        { id: crypto.randomUUID(), role: "user", content: message },
        { id: asstId, role: "assistant", content: "", pending: true },
      ]);

      const controller = new AbortController();
      abortRef.current = controller;
      let terminal = false;

      try {
        const response = await fetch("/api/chat", {
          method: "POST",
          headers: {
            "content-type": "application/json",
            accept: "text/event-stream",
          },
          body: JSON.stringify({ message, history, memory: memoryRef.current }),
          signal: controller.signal,
          cache: "no-store",
        });
        if (response.status === 429 || response.status === 403) {
          const data = (await response.json().catch(() => ({}))) as { error?: string };
          throw new Error(
            data.error || "Muitas mensagens em pouco tempo. Espere um pouco e continue a avaliação.",
          );
        }
        const contentType = response.headers.get("content-type") ?? "";
        if (!contentType.includes("text/event-stream")) {
          const data = (await response.json().catch(() => ({}))) as { error?: string };
          throw new Error(data.error || "Falha no atendimento");
        }
        if (!response.ok) throw new Error("Falha no atendimento");

        await readEvents(response, controller.signal, (event) => {
          if (event.type === "status" && typeof event.text === "string") setStatus(event.text);
          if (event.type === "reply" && typeof event.text === "string") {
            terminal = true;
            memoryRef.current = event.memory ?? null;
            setStatus(null);
            beginReveal(asstId, event.text);
          }
          if (event.type === "error") {
            terminal = true;
            failTurn(
              asstId,
              typeof event.error === "string" ? event.error : "Falha no atendimento",
              message,
            );
          }
        });
        if (!terminal && !controller.signal.aborted) {
          failTurn(asstId, "A consulta encerrou sem resposta.", message);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          if (!terminal) {
            updateTurn(asstId, (turn) => ({
              ...turn,
              pending: false,
              interrupted: Boolean(turn.content),
              content: turn.content || "Interrompi a consulta. Pode perguntar de novo.",
            }));
            setLive("Consulta interrompida.");
          }
          return;
        }
        const detail = err instanceof Error ? err.message : "Falha no atendimento";
        failTurn(asstId, detail, message);
      } finally {
        busyRef.current = false;
        setLoading(false);
        setStatus(null);
        abortRef.current = null;
        setFocusNonce((nonce) => nonce + 1);
      }
    },
    [beginReveal, commitTurns, failTurn, flushReveal, updateTurn],
  );

  function stop() {
    abortRef.current?.abort();
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (loading) {
      stop();
      return;
    }
    void send(input);
  }

  function onComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (!busyRef.current) void send(input);
    }
  }

  function onThreadScroll() {
    const thread = threadRef.current;
    if (!thread) return;
    const gap = thread.scrollHeight - thread.scrollTop - thread.clientHeight;
    const previous = lastScrollTop.current;
    lastScrollTop.current = thread.scrollTop;
    const fromPin = pinnedTop.current != null && Math.abs(thread.scrollTop - pinnedTop.current) < 2;
    if (fromPin) {
      if (gap < 48) stickRef.current = true;
      return;
    }
    if (thread.scrollTop < previous - 1) stickRef.current = false;
    else if (gap < 48) stickRef.current = true;
  }

  const showSuggestions = !turns.some((turn) => turn.role === "user");
  const statusLine = status ? `${status}${slow ? " Ainda trabalhando nisso…" : ""}` : null;
  const describedBy = input.length >= MAX_MESSAGE - 400 ? "composer-hint composer-count" : "composer-hint";

  return (
    <main className="shell">
      <p className="sr-only" aria-live="polite" aria-atomic="true">
        {live}
      </p>
      {alertLive ? (
        <p className="sr-only" role="alert">
          {alertLive}
        </p>
      ) : null}

      <header className="brand">
        <svg className="mark" viewBox="0 0 32 32" aria-hidden="true">
          <circle cx="16" cy="16" r="10" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <circle cx="16" cy="16" r="3.5" fill="currentColor" />
        </svg>
        <div>
          <h1 translate="no">Empório da Música</h1>
          <p>Atendimento da loja em Campo Grande, MS.</p>
        </div>
      </header>

      <div
        id="conversa"
        className="thread"
        role="region"
        aria-label="Conversa"
        tabIndex={0}
        ref={threadRef}
        onScroll={onThreadScroll}
      >
        {turns.map((turn) => (
          <article
            key={turn.id}
            className={`msg msg-${turn.role === "user" ? "user" : "bot"}${
              turn.id === "greeting" ? "" : " is-new"
            }${turn.error ? " is-error" : ""}`}
            aria-label={turn.role === "user" ? "Você" : "Empório da Música"}
            aria-busy={turn.pending ? true : undefined}
          >
            {turn.pending && !turn.content && statusLine ? (
              <p className="status">
                <span className="dots" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
                {statusLine}
              </p>
            ) : (
              <div className="msg-body">
                <ChatMarkdown text={turn.content} caret={Boolean(turn.pending && turn.content)} />
              </div>
            )}
            {turn.interrupted ? <p className="caption">Resposta interrompida.</p> : null}
          </article>
        ))}

        {showSuggestions ? (
          <div className="suggestions" role="group" aria-label="Sugestões">
            {SUGGESTIONS.map((question) => (
              <button
                key={question}
                type="button"
                className="suggestion"
                disabled={loading}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => void send(question)}
              >
                {question}
              </button>
            ))}
          </div>
        ) : null}
      </div>

      <form className="composer" onSubmit={onSubmit}>
        {formError ? (
          <p className="banner banner-error" role="alert">
            {formError}
          </p>
        ) : !online ? (
          <p className="banner" role="status">
            Sem conexão. Você pode escrever. O envio volta quando a rede voltar.
          </p>
        ) : null}

        <div className="composer-bar">
          <label className="sr-only" htmlFor="composer">
            Mensagem
          </label>
          <textarea
            id="composer"
            ref={composerRef}
            className="composer-input"
            name="message"
            rows={1}
            value={input}
            maxLength={MAX_MESSAGE}
            placeholder="Pergunte sobre instrumentos, preços ou entregas…"
            autoComplete="off"
            autoCapitalize="sentences"
            enterKeyHint="send"
            aria-describedby={describedBy}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={onComposerKeyDown}
          />
          <button
            type={loading ? "button" : "submit"}
            className="composer-send"
            data-mode={loading ? "stop" : "send"}
            disabled={!loading && !input.trim()}
            aria-label={loading ? "Parar a consulta" : undefined}
            onMouseDown={(event) => event.preventDefault()}
            onClick={loading ? stop : undefined}
          >
            {loading ? "Parar" : "Enviar"}
          </button>
        </div>
        <p id="composer-hint" className="hint">
          Enter envia. Shift+Enter quebra a linha.
        </p>
        {input.length >= MAX_MESSAGE - 400 ? (
          <p id="composer-count" className="hint" aria-live="polite">
            {input.length.toLocaleString("pt-BR")} de {MAX_MESSAGE.toLocaleString("pt-BR")} caracteres
          </p>
        ) : null}
      </form>
    </main>
  );
}
