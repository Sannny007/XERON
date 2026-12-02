"use client";

import { useCallback, useEffect, useState } from "react";
import type { Task } from "@xeron/contracts";
import { api } from "@/lib/api";
import { useVoice } from "@/lib/useVoice";
import { ChatPanel } from "./ChatPanel";
import { ModuleStatus, StatusChips } from "./Status";
import { TaskPanel } from "./TaskPanel";
import { VoiceControls } from "./VoiceControls";

export default function Dashboard() {
  const voice = useVoice();
  const [tasks, setTasks] = useState<Task[]>([]);

  const refresh = useCallback(async () => {
    try {
      setTasks((await api.listTasks()).tasks);
    } catch {
      // The status chip already shows when the API is offline.
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-[0.18em]">XERON</h1>
          <p className="text-sm text-ink2">
            Personal AI companion - dashboard preview
          </p>
        </div>
        <StatusChips />
      </header>

      <main className="grid gap-4 md:grid-cols-2">
        <ChatPanel onTasksChanged={refresh} speak={voice.speak} />
        <TaskPanel tasks={tasks} onChanged={refresh} />
        <VoiceControls voice={voice} />
        <ModuleStatus />
      </main>

      <footer className="mt-6 text-sm text-ink2">
        Status labels are honest by design: Working means it has passing
        automated tests.
      </footer>
    </div>
  );
}
