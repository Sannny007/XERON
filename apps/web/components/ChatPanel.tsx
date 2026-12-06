"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import type { ChatSessionMessage, ChatSessionSummary } from "@xeron/contracts";
import { api } from "@/lib/api";
import { XeronAvatar, type XeronMode } from "./XeronAvatar";

interface Message {
  id: string;
  who: "user" | "bot";
  text: string;
}

const RECORDING_MS = 6000;
const ACTIVE_SESSION_KEY = "xeron.active-chat-session";
const WELCOME_MESSAGE: Message = {
  id: "welcome",
  who: "bot",
  text: "Namaste. Main XERON hoon. Aap bol sakte hain ya neeche type kar sakte hain.",
};

function toMessage(message: ChatSessionMessage): Message {
  return {
    id: message.id,
    who: message.role === "user" ? "user" : "bot",
    text: message.content,
  };
}

function writeAscii(view: DataView, offset: number, value: string) {
  for (let index = 0; index < value.length; index += 1) {
    view.setUint8(offset + index, value.charCodeAt(index));
  }
}

function encodeWav(samples: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  writeAscii(view, 0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeAscii(view, 8, 'WAVE');
  writeAscii(view, 12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeAscii(view, 36, 'data');
  view.setUint32(40, samples.length * 2, true);

  for (let index = 0; index < samples.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, samples[index]));
    view.setInt16(44 + index * 2, sample < 0 ? sample * 32768 : sample * 32767, true);
  }
  return new Blob([buffer], { type: 'audio/wav' });
}

async function recordWav(durationMs: number): Promise<Blob> {
  let stream: MediaStream | undefined;
  let context: AudioContext | undefined;
  let source: MediaStreamAudioSourceNode | undefined;
  let processor: ScriptProcessorNode | undefined;
  const chunks: Float32Array[] = [];

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    context = new AudioContext();
    await context.resume();
    source = context.createMediaStreamSource(stream);
    processor = context.createScriptProcessor(4096, 1, 1);
    processor.onaudioprocess = (event) => {
      chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
      event.outputBuffer.getChannelData(0).fill(0);
    };
    source.connect(processor);
    processor.connect(context.destination);
    await new Promise<void>((resolve) => window.setTimeout(resolve, durationMs));
    processor.onaudioprocess = null;

    const sampleCount = chunks.reduce((total, chunk) => total + chunk.length, 0);
    if (sampleCount === 0) throw new Error('Microphone returned no audio');
    const samples = new Float32Array(sampleCount);
    let offset = 0;
    for (const chunk of chunks) {
      samples.set(chunk, offset);
      offset += chunk.length;
    }
    return encodeWav(samples, context.sampleRate);
  } finally {
    processor?.disconnect();
    source?.disconnect();
    stream?.getTracks().forEach((track) => track.stop());
    if (context && context.state !== 'closed') await context.close();
  }
}

export function ChatPanel({
  onTasksChanged,
  speak,
  speaking,
}: {
  onTasksChanged: () => Promise<void>;
  speak: (text: string) => void;
  speaking: boolean;
}) {
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState("");
  const [historyReady, setHistoryReady] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const nextId = useRef(1);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    void (async () => {
      const { sessions: available } = await api.listChatSessions();
      if (!active) return;
      let selectedId = "";
      try {
        selectedId = window.localStorage.getItem(ACTIVE_SESSION_KEY) ?? "";
      } catch {
        selectedId = "";
      }

      const existing = available.find((session) => session.id === selectedId);
      const detail = existing ? await api.getChatSession(existing.id) : undefined;
      if (!active) return;
      const created = detail ? undefined : await api.createChatSession();
      const current = detail?.session ?? created;
      if (!current) throw new Error("Could not initialize a chat session.");
      const nextSessions = created ? [created, ...available] : available;
      if (!active) return;

      setSessions(nextSessions);
      setSessionId(current.id);
      setMessages(detail?.messages.length ? detail.messages.map(toMessage) : [WELCOME_MESSAGE]);
      try {
        window.localStorage.setItem(ACTIVE_SESSION_KEY, current.id);
      } catch {
        setHistoryError("Active chat could not be remembered by this browser.");
      }
      setHistoryReady(true);
    })().catch((error: unknown) => {
      if (active) {
        setHistoryError(error instanceof Error ? error.message : "Chat history could not be loaded.");
      }
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [messages]);

  const push = (who: Message["who"], text: string) =>
    setMessages((current) => [...current, { id: String(nextId.current++), who, text }]);

  async function refreshSessions() {
    const result = await api.listChatSessions();
    setSessions(result.sessions);
  }

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy || !historyReady || !sessionId) return;
    push("user", message);
    setInput("");
    setBusy(true);
    try {
      const res = await api.chat(message, sessionId);
      push("bot", res.reply);
      await refreshSessions();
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

  async function selectSession(id: string) {
    if (!id || id === sessionId || busy) return;
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const detail = await api.getChatSession(id);
      setSessionId(id);
      setMessages(detail.messages.length ? detail.messages.map(toMessage) : [WELCOME_MESSAGE]);
      setConfirmDelete(false);
      try {
        window.localStorage.setItem(ACTIVE_SESSION_KEY, id);
      } catch {
        setHistoryError("Active chat could not be remembered by this browser.");
      }
    } catch (error) {
      setHistoryError(error instanceof Error ? error.message : "Could not open that conversation.");
    } finally {
      setHistoryLoading(false);
    }
  }

  async function startNewConversation() {
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const created = await api.createChatSession();
      setSessions((current) => [created, ...current]);
      setSessionId(created.id);
      setMessages([WELCOME_MESSAGE]);
      setConfirmDelete(false);
      try {
        window.localStorage.setItem(ACTIVE_SESSION_KEY, created.id);
      } catch {
        setHistoryError("Active chat could not be remembered by this browser.");
      }
    } catch (error) {
      setHistoryError(error instanceof Error ? error.message : "Could not start a conversation.");
    } finally {
      setHistoryLoading(false);
    }
  }

  async function deleteCurrentConversation() {
    if (!sessionId) return;
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    setHistoryLoading(true);
    setHistoryError("");
    try {
      await api.deleteChatSession(sessionId);
      const remaining = sessions.filter((session) => session.id !== sessionId);
      setSessions(remaining);
      setSessionId("");
      setMessages([WELCOME_MESSAGE]);
      setConfirmDelete(false);
      try {
        window.localStorage.removeItem(ACTIVE_SESSION_KEY);
      } catch {
        setHistoryError("Active chat could not be cleared from this browser.");
      }
      const created = await api.createChatSession();
      setSessions([created, ...remaining]);
      setSessionId(created.id);
      setMessages([WELCOME_MESSAGE]);
      setConfirmDelete(false);
      try {
        window.localStorage.setItem(ACTIVE_SESSION_KEY, created.id);
      } catch {
        setHistoryError("Active chat could not be remembered by this browser.");
      }
    } catch (error) {
      setHistoryError(error instanceof Error ? error.message : "Could not delete the conversation.");
    } finally {
      setHistoryLoading(false);
    }
  }

  async function recordVoice() {
    if (busy) return;
    setBusy(true);
    setVoiceStatus("Microphone active for 6 seconds. Speak now.");
    try {
      const audio = await recordWav(RECORDING_MS);
      setVoiceStatus("Transcribing locally...");
      const result = await api.transcribe(audio);
      if (!result.transcript.trim()) {
        setVoiceStatus("No speech was decoded. Try again or type your message.");
        return;
      }
      setInput(result.transcript);
      setVoiceStatus(
        result.transcript.length > 300
          ? "Transcript ready; shorten it to 300 characters, review, then send."
          : "Transcript ready. Review or edit it before sending.",
      );
    } catch (error) {
      setVoiceStatus(
        `Voice input failed: ${error instanceof Error ? error.message : "unknown error"}`,
      );
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void send(input);
  }

  const listening =
    busy &&
    (voiceStatus.startsWith("Microphone") ||
      voiceStatus.startsWith("Transcribing"));
  const mode: XeronMode = speaking
    ? "speaking"
    : listening
      ? "listening"
      : busy
        ? "thinking"
        : "ready";

  return (
    <section className="w-full max-w-3xl">
      <div className="flex flex-col items-center">
        <XeronAvatar mode={mode} />
        <p className="mt-1 text-center text-sm text-ink2">
          Speak naturally, or type a message
        </p>
        <p className="mt-1 text-center text-xs text-amber-200/70">
          General knowledge answers are limited in this build.
        </p>
      </div>

      <div className="mx-auto mt-4 flex w-full max-w-2xl flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-slate-950/35 p-3">
        <label className="flex min-w-0 flex-1 items-center gap-2 text-xs text-ink2">
          <span className="shrink-0">History</span>
          <select
            aria-label="Conversation history"
            value={sessionId}
            onChange={(event) => void selectSession(event.target.value)}
            disabled={!historyReady || historyLoading || busy}
            className="min-w-0 flex-1 rounded-lg border border-white/10 bg-slate-900 px-2 py-2 text-xs text-white disabled:opacity-50"
          >
            {sessions.map((session) => (
              <option key={session.id} value={session.id}>
                {session.title} ({session.messageCount})
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => void startNewConversation()}
          disabled={!historyReady || historyLoading || busy}
          className="rounded-lg border border-cyan-100/20 px-3 py-2 text-xs text-cyan-50 hover:bg-cyan-100/10 disabled:opacity-50"
        >
          New chat
        </button>
        <button
          type="button"
          onClick={() => void deleteCurrentConversation()}
          disabled={!historyReady || historyLoading || busy}
          className="rounded-lg border border-rose-200/20 px-3 py-2 text-xs text-rose-100 hover:bg-rose-100/10 disabled:opacity-50"
        >
          {confirmDelete ? "Confirm delete" : "Delete chat"}
        </button>
      </div>
      <p className="mx-auto mt-2 max-w-2xl text-center text-xs text-ink2">
        Conversation text is stored unencrypted in this app&apos;s local SQLite database. Delete a chat to remove it.
      </p>
      {historyError && (
        <p role="alert" className="mt-2 text-center text-sm text-rose-200">
          Chat history error: {historyError}
        </p>
      )}

      <div
        ref={logRef}
        aria-live="polite"
        className="mx-auto mt-5 flex max-h-44 min-h-12 w-full max-w-2xl flex-col gap-3 overflow-y-auto rounded-2xl border border-white/10 bg-slate-950/45 p-4 shadow-inner"
      >
        {messages.map((m) => (
          <div
            key={m.id}
            className={`max-w-[90%] rounded-2xl border px-4 py-2.5 text-sm leading-relaxed ${
              m.who === "user"
                ? "self-end border-cyan-200/20 bg-cyan-300/10 text-cyan-50"
                : "self-start border-white/10 bg-white/[0.04] text-slate-100"
            }`}
          >
            <span className="mb-1 block font-mono text-[10px] uppercase tracking-[0.18em] text-ink2">
              {m.who === "user" ? "You" : "XERON"}
            </span>
            <p className="whitespace-pre-wrap break-words">{m.text}</p>
          </div>
        ))}
      </div>

      <div className="mt-5 flex flex-col items-center gap-3">
        <button
          type="button"
          onClick={() => void recordVoice()}
          disabled={busy || historyLoading || !historyReady || !sessionId}
          aria-label="Start six-second microphone recording"
          className="group relative grid size-16 place-items-center rounded-full border border-cyan-100/35 bg-cyan-300/10 text-cyan-50 shadow-[0_0_35px_rgba(76,201,240,0.18)] transition duration-200 hover:scale-105 hover:bg-cyan-300/20 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-cyan-100 disabled:cursor-wait disabled:opacity-60"
        >
          <span className="absolute inset-[-7px] rounded-full border border-cyan-100/10 transition group-hover:border-cyan-100/25" />
          <svg
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
            className="relative size-6"
          >
            <rect x="9" y="2.5" width="6" height="12" rx="3" stroke="currentColor" strokeWidth="1.7" />
            <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3.5m-4 0h8" stroke="currentColor" strokeLinecap="round" strokeWidth="1.7" />
          </svg>
        </button>
        <p aria-live="polite" className="min-h-5 text-center text-sm text-ink2">
          {busy
            ? voiceStatus || "XERON is thinking..."
            : voiceStatus || "Press the microphone to speak for 6 seconds."}
        </p>
      </div>

      <form
        onSubmit={submit}
        className="mx-auto mt-3 flex w-full max-w-2xl gap-2 rounded-2xl border border-white/10 bg-slate-950/55 p-2 shadow-lg backdrop-blur-xl"
      >
        <label htmlFor="chat-input" className="sr-only">
          Message for XERON
        </label>
        <input
          id="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={300}
          disabled={!historyReady || historyLoading || !sessionId}
          placeholder="Type a message..."
          autoComplete="off"
          className="min-w-0 flex-1 bg-transparent px-3 py-2 text-sm text-white outline-none placeholder:text-slate-500 focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-cyan-200"
        />
        <button
          type="submit"
          disabled={busy || historyLoading || !historyReady || !sessionId}
          className="rounded-xl bg-cyan-200 px-5 py-2 text-sm font-semibold text-slate-950 transition hover:bg-cyan-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Send
        </button>
      </form>

      <p className="mt-3 text-center text-xs text-ink2">
        Voice recognition is experimental. XERON puts the transcript in the box for you to review before sending.
      </p>
    </section>
  );
}
