export type XeronMode = "ready" | "listening" | "thinking" | "speaking";

const MODE_LABEL: Record<XeronMode, string> = {
  ready: "READY",
  listening: "LISTENING",
  thinking: "THINKING",
  speaking: "SPEAKING",
};

export function XeronAvatar({ mode }: { mode: XeronMode }) {
  return (
    <div className="flex flex-col items-center" data-state={mode}>
      <div
        className="relative flex size-64 items-center justify-center sm:size-72"
        role="img"
        aria-label={`XERON ${MODE_LABEL[mode].toLowerCase()}`}
      >
        <div className="xeron-orbit absolute size-56 rounded-full border border-cyan-200/20 sm:size-64" />
        <div className="absolute size-44 rounded-full bg-cyan-300/10 blur-3xl sm:size-52" />
        <svg
          viewBox="0 0 180 190"
          fill="none"
          aria-hidden="true"
          className="xeron-avatar-breathe relative z-10 h-48 w-48 drop-shadow-[0_0_24px_rgba(76,201,240,0.28)] sm:h-56 sm:w-56"
        >
          <defs>
            <linearGradient id="xeron-face" x1="52" y1="18" x2="130" y2="122" gradientUnits="userSpaceOnUse">
              <stop stopColor="#dffaff" stopOpacity=".96" />
              <stop offset="1" stopColor="#4cc9f0" stopOpacity=".48" />
            </linearGradient>
            <linearGradient id="xeron-body" x1="38" y1="112" x2="145" y2="188" gradientUnits="userSpaceOnUse">
              <stop stopColor="#4cc9f0" stopOpacity=".38" />
              <stop offset="1" stopColor="#7c83ff" stopOpacity=".1" />
            </linearGradient>
          </defs>
          <path
            d="M33 185c3-37 22-57 57-57s54 20 57 57"
            fill="url(#xeron-body)"
            stroke="url(#xeron-face)"
            strokeOpacity=".7"
            strokeWidth="2"
          />
          <path
            d="M59 66c0-23 13-39 31-39s31 16 31 39v9c0 25-13 42-31 42S59 100 59 75v-9Z"
            fill="#0c1726"
            stroke="url(#xeron-face)"
            strokeWidth="2"
          />
          <path d="M71 72h11m16 0h11" stroke="#9df2ff" strokeLinecap="round" strokeWidth="3" />
          <path d="M82 94c5 4 11 4 16 0" stroke="#9df2ff" strokeLinecap="round" strokeWidth="2" />
          <path d="M72 55c6-7 12-10 18-10m18 10c-6-7-12-10-18-10" stroke="#dffaff" strokeOpacity=".42" strokeWidth="1.5" />
        </svg>
      </div>
      <h1 className="mt-[-0.5rem] text-3xl font-semibold tracking-[0.32em] text-white sm:text-4xl">
        XERON
      </h1>
      <p className="mt-2 font-mono text-xs tracking-[0.28em] text-cyan-100/70">
        {MODE_LABEL[mode]}
      </p>
    </div>
  );
}
