"use client";

import { useState, type FormEvent } from "react";
import type { Task } from "@xeron/contracts";
import { api } from "@/lib/api";
import { Card } from "./ui";

export function TaskPanel({
  tasks,
  onChanged,
}: {
  tasks: Task[];
  onChanged: () => Promise<void>;
}) {
  const [title, setTitle] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>): Promise<boolean> {
    try {
      setError("");
      await action();
      await onChanged();
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      return false;
    }
  }

  async function add(e: FormEvent) {
    e.preventDefault();
    const value = title.trim();
    if (!value || busy) return;
    setBusy(true);
    if (await run(() => api.createTask(value))) setTitle("");
    setBusy(false);
  }

  const open = tasks.filter((t) => !t.done).length;

  return (
    <Card title="Tasks">
      <form onSubmit={add} className="mb-3 flex gap-2">
        <label htmlFor="task-input" className="sr-only">
          New task
        </label>
        <input
          id="task-input"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={120}
          placeholder="Add a task..."
          autoComplete="off"
          className="min-w-0 flex-1 rounded-lg border border-white/10 bg-black/25 px-3 py-2 outline-none focus-visible:ring-2 focus-visible:ring-accent"
        />
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-accent px-4 py-2 font-semibold text-base transition-colors hover:bg-accent-strong disabled:opacity-50"
        >
          Add
        </button>
      </form>
      <p role="alert" className="min-h-6 text-sm text-bad">
        {error}
      </p>
      <ul>
        {tasks.map((task) => (
          <li
            key={task.id}
            className="flex items-center gap-3 border-b border-white/10 py-2"
          >
            <label className="flex flex-1 cursor-pointer items-center gap-3 wrap-break-word">
              <input
                type="checkbox"
                checked={task.done}
                onChange={(e) =>
                  void run(() => api.setDone(task.id, e.target.checked))
                }
                className="size-4 accent-accent"
              />
              <span className={task.done ? "text-ink2 line-through" : ""}>
                {task.title}
              </span>
            </label>
            <button
              type="button"
              aria-label={`Delete task: ${task.title}`}
              onClick={() => void run(() => api.deleteTask(task.id))}
              className="rounded-lg border border-white/10 px-3 py-1 text-sm text-ink2 transition-colors hover:border-bad hover:text-bad"
            >
              Delete
            </button>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-sm text-ink2">
        {tasks.length
          ? `${open} open, ${tasks.length - open} done`
          : "No tasks yet."}
      </p>
      <p className="mt-2 text-sm text-ink2">
        Stored in a real SQLite database on this laptop (data/xeron.db).
      </p>
    </Card>
  );
}
