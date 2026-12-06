"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, Pill, Tag, type Tone } from "./ui";

export function StatusChips() {
  const [health, setHealth] = useState<"checking" | "online" | "offline">(
    "checking",
  );
  const [label, setLabel] = useState("");
  const [net, setNet] = useState(true);

  useEffect(() => {
    let alive = true;
    const check = async () => {
      try {
        const h = await api.health();
        if (!alive) return;
        setHealth("online");
        setLabel(`${h.service} ${h.apiVersion}`);
      } catch {
        if (alive) setHealth("offline");
      }
    };
    void check();
    const id = setInterval(check, 5000);

    const goOnline = () => setNet(true);
    const goOffline = () => setNet(false);
    setNet(navigator.onLine);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      alive = false;
      clearInterval(id);
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  return (
    <div className="flex flex-wrap gap-2">
      <Pill
        tone={
          health === "online" ? "ok" : health === "offline" ? "bad" : "warn"
        }
      >
        {health === "online"
          ? `● ${label} online`
          : health === "offline"
            ? "✕ API offline"
            : "▲ checking API..."}
      </Pill>
      <Pill tone={net ? "ok" : "warn"}>
        {net ? "● network: online" : "▲ network: offline"}
      </Pill>
    </div>
  );
}

// Labels must stay honest: "Working" only when automated tests pass.
const MODULES: Array<[string, Tone, string]> = [
  ["Local API (Express)", "ok", "Working"],
  ["SQLite persistence", "ok", "Working"],
  ["User-controlled memory", "ok", "Working"],
  ["Conversation answers", "warn", "Limited"],
  ["Voice-first interface", "ok", "Working"],
  ["Voice output (OS voice)", "warn", "Temporary"],
  ["Own voice engine", "muted", "Planned"],
  ["Speech input (mic)", "warn", "Experimental"],
  ["Custom AI model", "muted", "Planned"],
  ["Windows app launcher", "warn", "Limited"],
  ["Windows file actions", "warn", "Limited"],
  ["Windows media agent", "muted", "Planned"],
  ["Android app", "muted", "Planned"],
  ["Device sync", "muted", "Planned"],
];

export function ModuleStatus() {
  return (
    <Card title="Module status">
      <ul>
        {MODULES.map(([name, tone, label]) => (
          <li
            key={name}
            className="flex items-center justify-between gap-3 border-b border-white/10 py-2 last:border-b-0"
          >
            <span>{name}</span>
            <Tag tone={tone}>{label}</Tag>
          </li>
        ))}
      </ul>
    </Card>
  );
}
