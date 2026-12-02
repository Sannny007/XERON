"use client";

import type { VoiceState } from "@/lib/useVoice";
import { Card } from "./ui";

const BUTTON =
  "rounded-lg border border-white/10 px-3 py-1 text-sm text-ink2 transition-colors hover:border-accent hover:text-accent disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-white/10 disabled:hover:text-ink2";

export function VoiceControls({ voice }: { voice: VoiceState }) {
  const noLocal = voice.supported && voice.voices.length === 0;

  return (
    <Card title="Voice (temporary)">
      <p className="mb-3 text-sm text-ink2">
        XERON&apos;s own voice engine is Planned (ADR-0008). Until then this
        uses your system voice, which is a pretrained model we did not build.
        Only local (offline) voices are offered. Off by default.
      </p>

      {!voice.supported && (
        <p className="text-sm text-warn">
          This browser has no speech synthesis.
        </p>
      )}

      {voice.supported && (
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={voice.enabled}
              onChange={(e) => voice.toggle(e.target.checked)}
              className="size-4 accent-accent"
            />
            Speak replies
          </label>
          <label htmlFor="voice-select" className="sr-only">
            Voice
          </label>
          <select
            id="voice-select"
            value={voice.voiceUri}
            disabled={noLocal}
            onChange={(e) => voice.choose(e.target.value)}
            className="min-w-0 max-w-full rounded-lg border border-white/10 bg-black/25 px-2 py-1 text-sm"
          >
            {voice.voices.map((v) => (
              <option key={v.voiceURI} value={v.voiceURI}>
                {v.name} ({v.lang})
              </option>
            ))}
          </select>
          <button
            type="button"
            className={BUTTON}
            disabled={noLocal}
            onClick={() => voice.speakNow("Namaste Sir, main XERON hoon.")}
          >
            Test voice
          </button>
          <button type="button" className={BUTTON} onClick={voice.stop}>
            Stop
          </button>
        </div>
      )}

      {voice.supported && (
        <p className="mt-3 text-sm text-ink2">
          {noLocal
            ? "No local voice found, so XERON stays silent (online voices are never used)."
            : `${voice.voices.length} local voice(s) found, ${voice.hidden} online voice(s) hidden.`}
        </p>
      )}

      <div className="mt-4 border-t border-white/10 pt-4">
        <button
          type="button"
          disabled
          title="Needs XERON's own speech recognizer, which is not built yet"
          className={BUTTON}
        >
          Mic (Planned)
        </button>
        <p className="mt-2 text-sm text-ink2">
          Speech input needs our own recognizer. Browser recognition sends audio
          to online servers, so it is not used.
        </p>
      </div>
    </Card>
  );
}
