import type { ReactNode } from "react";

export type Tone = 'ok' | 'warn' | 'bad' | 'muted';

const TONE: Record<Tone, string> = {
  ok: 'text-ok border-ok/40',
  warn: 'text-warn border-warn/40',
  bad: 'text-bad border-bad/40',
  muted: 'text-ink2 border-white/10',
};

export function Card({
  title,
  children,
  className = '',
} : {
  title: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-3xl border border-white/10 bg-white/5 p-6 backdrop-blur-xl ${className}`}>
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-[0.12em] text-ink2">{title}</h2>
      {children}
    </section>
  );
}

export function Pill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`rounded-full border bg-white/5 px-3 py-1 font-mono text-sm ${TONE[tone]}`}>
      {children}
    </span>
  );
}

export function Tag({ tone, children }: { tone: Tone, children: ReactNode }) {
  return (
    <span className={`whitespace-nowrap rounded-full border px-2.5 py-0.5 font-mono text-xs ${TONE[tone]}`}>
      {children}
    </span>
  );
}