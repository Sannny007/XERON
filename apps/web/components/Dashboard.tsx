"use client";

import { useCallback, useEffect, useState } from "react";
import type { Memory, Task } from "@xeron/contracts";
import { api } from "@/lib/api";
import { useVoice } from "@/lib/useVoice";
import { ChatPanel } from "./ChatPanel";
import { ModuleStatus, StatusChips } from "./Status";
import { TaskPanel } from "./TaskPanel";
import { VoiceControls } from "./VoiceControls";
import { MemoryPanel } from "./MemoryPanel";

export default function Dashboard() {
  const voice = useVoice();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [memories, setMemories] = useState<Memory[]>([]);

  const refresh = useCallback(async () => {
    try {
      const [taskResult, memoryResult] = await Promise.all([
        api.listTasks(),
        api.listMemories(),
      ]);
      setTasks(taskResult.tasks);
      setMemories(memoryResult.memories);
    } catch {
      // The status chip already shows when the API is offline.
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <div className="relative isolate min-h-screen overflow-hidden">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_50%_42%,rgba(19,81,111,0.2),transparent_44%)]"
      />
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-5 sm:px-8">
        <div className="font-mono text-sm font-semibold tracking-[0.24em] text-cyan-100/80">
          XERON <span className="ml-1 text-[10px] tracking-widest text-ink2">LOCAL</span>
        </div>
        <StatusChips />
      </header>

      <main className="mx-auto flex min-h-[calc(100svh-8rem)] w-full max-w-6xl flex-col items-center justify-center gap-6 px-4 pb-8 sm:px-8">
        <ChatPanel
          onTasksChanged={refresh}
          speak={voice.speak}
          speaking={voice.speaking}
        />
        <details className="group w-full max-w-3xl rounded-2xl border border-white/10 bg-slate-950/45 px-4 py-3 shadow-xl backdrop-blur-xl">
          <summary className="cursor-pointer list-none text-center text-sm text-ink2 transition-colors hover:text-cyan-100">
            <span className="group-open:hidden">Settings and tasks</span>
            <span className="hidden group-open:inline">Hide settings and tasks</span>
          </summary>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <VoiceControls voice={voice} />
            <TaskPanel tasks={tasks} onChanged={refresh} />
            <MemoryPanel memories={memories} onChanged={refresh} />
            <div className="md:col-span-2">
              <ModuleStatus />
            </div>
          </div>
        </details>
      </main>

      <footer className="px-4 pb-5 text-center text-xs text-ink2">
        Microphone starts only when you press the button. Review recognized text before sending.
      </footer>
    </div>
  );
}
