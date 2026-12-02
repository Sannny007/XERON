"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { Card } from "./ui";

interface Message {
  id: number;
  who: "user" | "bot";
  text: string;
}

const SUGGESTIONS = [
  "hello",
  "time kya hai",
  "system status",
  "tasks dikhao",
  "help",
];

export function ChatPanel({
  onTasksChanged,
  speak,
}: {
  onTasksChanged: () => Promise<void>;
  speak: (text: string) => void;
}) {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 0,
      who: "bot",
      text: 'Namaste Sir! Main XERON hoon. "help" likhiye, to batata hoon ki main abhi kya kar sakta hoon.',
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [messages]);

  const push = (who: Message["who"], text: string) =>
    setMessages((current) => [...current, { id: nextId.current++, who, text }]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    push("user", message);
    setInput("");
    setBusy(true);
    try {
      const res = await api.chat(message);
      push("bot", res.reply);
      speak(res.reply);
      if (res.refresh) await onTasksChanged();
    } catch (e) {
      push(
        "bot",
        `Sir, server se baat nahi ho pa rahi: ${e instanceof Error ? e.message : ""}`,
      );
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void send(input);
  }

  return (
    <Card title="Talk to XERON" className="md:col-span-2">
      <p className="mb-3 text-sm text-ink2">
        Brain: rule-based v0 (deterministic). This is not the custom neural
        model, which is Planned. Chat text is not saved; only action types go to
        the audit log.
      </p>
      <div
        ref={logRef}
        aria-live="polite"
        className="mb-3 flex h-80 flex-col gap-3 overflow-y-auto rounded-lg border border-white/10 bg-black/25 p-3"
      >
        {messages.map((m) => (
          <div
            key={m.id}
            className={`max-w-[85%] rounded-2xl border border-white/10 px-3 py-2 ${
              m.who === "user"
                ? "self-end bg-accent/15"
                : "self-start bg-white/5"
            }`}
          >
            <span className="block font-mono text-xs text-ink2">
              {m.who === "user" ? "You" : "XERON"}
            </span>
            <p className="whitespace-pre-wrap break-words">{m.text}</p>
          </div>
        ))}
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => void send(s)}
            className="rounded-full border border-white/10 px-3 py-1 text-sm text-ink2 transition-colors hover:border-accent hover:text-accent"
          >
            {s}
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="flex gap-2">
        <label htmlFor="chat-input" className="sr-only">
          Message to XERON
        </label>
        <input
          id="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={300}
          placeholder="XERON se kuch kaho... (help likho)"
          autoComplete="off"
          className="min-w-0 flex-1 rounded-lg border border-white/10 bg-black/25 px-3 py-2 outline-none focus-visible:ring-2 focus-visible:ring-accent"
        />
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-accent px-4 py-2 font-semibold text-base transition-colors hover:bg-accent-strong disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </Card>
  );
}
