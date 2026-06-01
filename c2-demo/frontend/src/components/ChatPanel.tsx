import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { API_BASE } from "../api";

type ChatMsg = { role: "user" | "assistant" | "system"; content: string };
type ChatAction = {
  type: string;
  payload: Record<string, unknown>;
};
type ChatResponse = { reply: string; actions?: ChatAction[] };
type ExternalPrompt = { key: number; content: string };
const COMINT_ANALYSIS_URL = "/media/airbushlt_rus_trs_trad.mkv";
const THINKING_FRAMES = ["", ".", "..", "..."] as const;
const THINKING_MIN_MS = 1000;
const THINKING_MAX_MS = 3000;
const SCENARIO_CLICK_PROMPTS = [
  "Montre moi les données que tu as sur RUS-HQ-COMINT",
  "Donne moi la liste des drones à proximité pouvant aller observer la zone pour confirmer ou non la pésence du PC",
  "Rédige moi un ordre de demande de reconnaissance sur RUS-HQ-COMINT pour le drone sélectionné",
  "Confirmation de RUS-HQ-COMINT comme ennemi",
] as const;

const INITIAL_MESSAGES: ChatMsg[] = [
  { role: "assistant", content: "Chat C2 prêt. Dis-moi quoi faire (ex: “liste les drones dispo”)." },
];

export function ChatPanel({
  onActions,
  resetToken,
  onLinkClick,
  onLinkHover,
  externalPrompt,
}: {
  onActions: (a: ChatAction[]) => void;
  resetToken: number;
  onLinkClick?: (url: string, label?: string) => void;
  onLinkHover?: (url: string, isHovering: boolean) => void;
  externalPrompt?: ExternalPrompt | null;
}) {
  const [messages, setMessages] = useState<ChatMsg[]>([
    ...INITIAL_MESSAGES,
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [thinkingFrame, setThinkingFrame] = useState(0);
  const [scenarioPromptIndex, setScenarioPromptIndex] = useState(0);
  const [typingScenarioPrompt, setTypingScenarioPrompt] = useState(false);
  const typingTimerRef = useRef<number | null>(null);
  const typingSequenceRef = useRef(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const canSend = useMemo(
    () => input.trim().length > 0 && !loading && !typingScenarioPrompt,
    [input, loading, typingScenarioPrompt]
  );

  function clearTypingTimer() {
    if (typingTimerRef.current !== null) {
      window.clearTimeout(typingTimerRef.current);
      typingTimerRef.current = null;
    }
  }

  async function waitTypingMs(ms: number, sequence: number): Promise<boolean> {
    return new Promise<boolean>((resolve) => {
      typingTimerRef.current = window.setTimeout(() => {
        typingTimerRef.current = null;
        resolve(sequence === typingSequenceRef.current);
      }, ms);
    });
  }

  function randomTypingDelay(char: string): number {
    let delay = 28 + Math.floor(Math.random() * 54);
    if (/[,.!?]/.test(char)) delay += 90 + Math.floor(Math.random() * 170);
    if (char === " " && Math.random() < 0.2) delay += 55 + Math.floor(Math.random() * 150);
    if (Math.random() < 0.08) delay += 80 + Math.floor(Math.random() * 170);
    return delay;
  }

  useEffect(() => {
    typingSequenceRef.current += 1;
    clearTypingTimer();
    setMessages([]);
    setInput("");
    setLoading(false);
    setThinkingFrame(0);
    setScenarioPromptIndex(0);
    setTypingScenarioPrompt(false);
  }, [resetToken]);

  useEffect(() => {
    return () => {
      typingSequenceRef.current += 1;
      clearTypingTimer();
    };
  }, []);

  useEffect(() => {
    if (!typingScenarioPrompt) return;
    const rafId = window.requestAnimationFrame(() => {
      const el = inputRef.current;
      if (!el) return;
      const end = el.value.length;
      el.focus();
      el.setSelectionRange(end, end);
      el.scrollLeft = el.scrollWidth;
    });
    return () => window.cancelAnimationFrame(rafId);
  }, [input, typingScenarioPrompt]);

  useEffect(() => {
    if (!loading) {
      setThinkingFrame(0);
      return;
    }
    const intervalId = window.setInterval(() => {
      setThinkingFrame((v) => (v + 1) % THINKING_FRAMES.length);
    }, 250);
    return () => window.clearInterval(intervalId);
  }, [loading]);

  function randomThinkingMs(): number {
    return THINKING_MIN_MS + Math.floor(Math.random() * (THINKING_MAX_MS - THINKING_MIN_MS + 1));
  }

  async function waitForThinking(startedAt: number, targetMs: number) {
    const elapsed = Date.now() - startedAt;
    if (elapsed >= targetMs) return;
    await new Promise<void>((resolve) => {
      window.setTimeout(resolve, targetMs - elapsed);
    });
  }

  async function sendPrompt(prompt: string) {
    const trimmed = prompt.trim();
    if (!trimmed || loading) return;

    const startedAt = Date.now();
    const thinkingTargetMs = randomThinkingMs();
    const next = [...messages, { role: "user", content: trimmed } as ChatMsg];
    setMessages(next);
    setLoading(true);

    try {
      const r = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages: next }),
      });

      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const data = (await r.json()) as ChatResponse;
      await waitForThinking(startedAt, thinkingTargetMs);

      setMessages((m) => [...m, { role: "assistant", content: data.reply ?? "(no text)" }]);
      const actions = data.actions ?? [];
      if (actions.length) onActions(actions);
    } catch (e) {
    await waitForThinking(startedAt, thinkingTargetMs);
    const message =
        e instanceof Error ? e.message : "Erreur inconnue";

    setMessages((m) => [
        ...m,
        { role: "assistant", content: `Erreur chat: ${message}` },
    ]);
    } finally {
      setLoading(false);
    }
  }

  async function send() {
    if (!canSend) return;
    const prompt = input.trim();
    setInput("");
    await sendPrompt(prompt);
  }

  async function simulateScenarioTypingAndSend(prompt: string) {
    const sequence = typingSequenceRef.current + 1;
    typingSequenceRef.current = sequence;
    clearTypingTimer();
    setTypingScenarioPrompt(true);
    setInput("");

    try {
      for (const char of prompt) {
        if (typingSequenceRef.current !== sequence) return;
        setInput((prev) => `${prev}${char}`);
        const keepGoing = await waitTypingMs(randomTypingDelay(char), sequence);
        if (!keepGoing) return;
      }

      const pauseBeforeSend = 140 + Math.floor(Math.random() * 220);
      const keepGoing = await waitTypingMs(pauseBeforeSend, sequence);
      if (!keepGoing) return;
      setInput("");
    } finally {
      if (typingSequenceRef.current === sequence) {
        setTypingScenarioPrompt(false);
      }
    }

    await sendPrompt(prompt);
  }

  function handleInputClick() {
    if (loading || typingScenarioPrompt) return;
    if (scenarioPromptIndex >= SCENARIO_CLICK_PROMPTS.length) return;
    const prompt = SCENARIO_CLICK_PROMPTS[scenarioPromptIndex];
    setScenarioPromptIndex((v) => v + 1);
    void simulateScenarioTypingAndSend(prompt);
  }

  useEffect(() => {
    if (!externalPrompt) return;
    void sendPrompt(externalPrompt.content);
  }, [externalPrompt?.key]);

  function renderMessageContent(content: string): ReactNode {
    const linkPattern = /\[([^\]]+)\]\((https?:\/\/[^\s)]+|\/[^\s)]+)\)|\b(intercept_communication)\b/g;
    const parts: ReactNode[] = [];
    let lastIndex = 0;
    let match: RegExpExecArray | null = null;
    let key = 0;

    while ((match = linkPattern.exec(content)) !== null) {
      if (match.index > lastIndex) parts.push(content.slice(lastIndex, match.index));

      const isMarkdownLink = Boolean(match[1] && match[2]);
      const label = isMarkdownLink ? match[1] : "intercept_communication";
      const url = isMarkdownLink ? match[2] : COMINT_ANALYSIS_URL;
      parts.push(
        <a
          key={`msg-link-${key++}`}
          href={url}
          onClick={(e) => {
            if (!onLinkClick) return;
            e.preventDefault();
            onLinkClick(url, label);
          }}
          onMouseEnter={() => onLinkHover?.(url, true)}
          onMouseLeave={() => onLinkHover?.(url, false)}
          target={onLinkClick ? undefined : "_blank"}
          rel={onLinkClick ? undefined : "noopener noreferrer"}
          style={{ color: "#8ac8ff", textDecoration: "underline" }}
        >
          {label}
        </a>
      );
      lastIndex = match.index + match[0].length;
    }

    if (parts.length === 0) return content;
    if (lastIndex < content.length) parts.push(content.slice(lastIndex));
    return <>{parts}</>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", width: "100%", height: "100%", minHeight: 0 }}>
      <div style={{ padding: 12, borderBottom: "1px solid #222" }}>
        <div style={{ fontWeight: 700 }}>C2 Chat</div>
      </div>

      <div style={{ flex: 1, minHeight: 0, overflow: "auto", padding: 12 }}>
        {messages.map((m, i) => (
          <div key={i} style={{ marginBottom: 10 }}>
            <div style={{ fontSize: 12, opacity: 0.65, marginBottom: 4 }}>
              {m.role === "user" ? "Vous" : m.role === "assistant" ? "Assistant" : "Système"}
            </div>
            <div
              style={{
                whiteSpace: "pre-wrap",
                padding: 10,
                borderRadius: 10,
                border: "1px solid #222",
              }}
            >
              {renderMessageContent(m.content)}
            </div>
          </div>
        ))}
        {loading && (
          <div style={{ marginBottom: 10 }}>
            <div style={{ fontSize: 12, opacity: 0.65, marginBottom: 4 }}>Assistant</div>
            <div
              style={{
                whiteSpace: "pre-wrap",
                padding: 10,
                borderRadius: 10,
                border: "1px solid #2a3440",
                color: "rgba(230,245,255,0.88)",
              }}
            >
              {`réflexion en cours${THINKING_FRAMES[thinkingFrame]}`}
            </div>
          </div>
        )}
      </div>

      <div style={{ padding: 12, borderTop: "1px solid #222", display: "flex", gap: 8 }}>
        <input
          ref={inputRef}
          value={input}
          onChange={(e) => {
            if (typingScenarioPrompt) return;
            setInput(e.target.value);
          }}
          onClick={handleInputClick}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
          placeholder="Ex: “propose les drones dispo pour observer cette zone”"
          style={{ flex: 1, padding: 10, borderRadius: 10, border: "1px solid #222" }}
        />
        <button
          onClick={send}
          disabled={!canSend}
          style={{ padding: "10px 14px", borderRadius: 10, border: "1px solid #222" }}
        >
          {loading ? "..." : "Envoyer"}
        </button>
      </div>
    </div>
  );
}
