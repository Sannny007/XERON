"use client";

import { useState, type FormEvent } from "react";
import type { Memory } from "@xeron/contracts";
import { api } from "@/lib/api";
import { Card } from "./ui";

export function MemoryPanel({
  memories,
  onChanged,
}: {
  memories: Memory[];
  onChanged: () => Promise<void>;
}) {
  const [content, setContent] = useState("");
  const [pendingDelete, setPendingDelete] = useState<Memory | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    const value = content.trim();
    if (!value || busy) return;
    setBusy(true);
    setError("");
    try {
      await api.createMemory(value);
      setContent("");
      await onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Memory save failed.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!pendingDelete || busy) return;
    setBusy(true);
    setError("");
    try {
      await api.deleteMemory(pendingDelete.id);
      setPendingDelete(null);
      await onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Memory delete failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="My memory">
      <p className="mb-3 text-sm text-ink2">
        XERON saves only what you explicitly add here or say with “remember that”.
        Memory stays in this laptop&apos;s SQLite database; it does not train the model.
        Don&apos;t save passwords or secrets.
      </p>
      <form onSubmit={save} className="flex gap-2">
        <label htmlFor="memory-input" className="sr-only">
          Memory for XERON
        </label>
        <input
          id="memory-input"
          value={content}
          onChange={(event) => setContent(event.target.value)}
          maxLength={240}
          placeholder="Remember a preference or useful fact..."
          className="min-w-0 flex-1 rounded-lg border border-white/10 bg-black/25 px-3 py-2 outline-none focus-visible:ring-2 focus-visible:ring-accent"
        />
        <button
          type="submit"
          disabled={busy || !content.trim()}
          className="rounded-lg bg-accent px-4 py-2 font-semibold text-base text-slate-950 transition hover:bg-accent-strong disabled:opacity-50"
        >
          Remember
        </button>
      </form>
      <p role="alert" className="mt-2 min-h-5 text-sm text-bad">
        {error}
      </p>
      <ul className="mt-2 divide-y divide-white/10">
        {memories.map((memory, index) => (
          <li key={memory.id} className="flex items-start gap-3 py-3">
            <span className="font-mono text-xs text-ink2">{index + 1}.</span>
            <p className="min-w-0 flex-1 break-words text-sm">{memory.content}</p>
            {pendingDelete?.id === memory.id ? (
              <span className="flex shrink-0 gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void remove()}
                  className="text-sm text-bad hover:underline disabled:opacity-50"
                >
                  Confirm
                </button>
                <button
                  type="button"
                  onClick={() => setPendingDelete(null)}
                  className="text-sm text-ink2 hover:underline"
                >
                  Cancel
                </button>
              </span>
            ) : (
              <button
                type="button"
                onClick={() => setPendingDelete(memory)}
                className="shrink-0 text-sm text-ink2 hover:text-bad"
              >
                Delete
              </button>
            )}
          </li>
        ))}
      </ul>
      {memories.length === 0 && (
        <p className="text-sm text-ink2">Nothing saved yet.</p>
      )}
    </Card>
  );
}
