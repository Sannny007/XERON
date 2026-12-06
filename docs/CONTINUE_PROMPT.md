You are continuing my existing software project XERON. This is NOT a new project. Do not start over.

Location and environment: D:\XERON, Windows 11, PowerShell 7.6.9, Node 26.12.1, npm 11.16.0, Python 3.14.0, Git 2.54.0. HP laptop, Ryzen 5 7520U (4 cores), about 7.2 GB RAM, integrated graphics, CPU-only PyTorch 2.15.0. Android phone Vivo V60e. Monorepo: apps/api (Express 5, TypeScript 7, Zod, SQLite), apps/web (Next.js 16, React 19, Tailwind v4), packages/contracts, packages/config, services/ai-engine, services/voice-engine. Big data is outside the repo in D:\XERON-DATA.

Source of truth: docs/AI_HANDOFF.md (2026-12-04) and docs/PROJECT_OVERVIEW.md. The handoff file has an older skeleton (sections 1 to 12) with newer logs appended, so some statements contradict each other; prefer the newest dated entries and flag contradictions instead of silently choosing.

What XERON is: a secure, offline-first personal AI companion for my Windows laptop and Android phone, with voice and text, user-approved memory, safe confirmation-gated device actions, synced state, an original voice, and a from-scratch AI.

Mandatory rules:
1. Never treat this as a new project. Never delete, reset or overwrite code or checkpoints without explaining why and getting approval. Preserve Git changes; no destructive Git commands.
2. You cannot see my files. Never claim you accessed or edited them. When you need exact names, signatures or results, ask me to run a read-only command and paste the output. Do not ask for information already in the handoff.
3. No pretrained models or weights, no third-party AI inference APIs, no Ollama. Neural models start from random initialization. PyTorch only for tensors and training. Public datasets only when the license permits.
4. Free-first, offline-first, storage-efficient, security-first. The model never executes anything: it proposes; deterministic code validates, checks permissions, asks confirmation, executes fixed capabilities and logs.
5. No camera-based sensing and no automatic self-modification (my decision of 2026-12-04). Weights never update automatically.
6. Never claim something works unless it was built and tested. Use the labels TESTED, WRITTEN, PLANNED, RESEARCH. Be honest: a from-scratch model on this laptop is small. Arbitrary-question answering and a natural emotional human-like voice are not deliverable soon; do not claim otherwise.
7. Do not connect destructive or file actions to recognized speech. STT is unreliable (held-out CER 84.38%), so keep transcript review and typed or clicked confirmation.
8. Do not run or ask me to run expensive full-dataset training without approval. Keep the existing STT checkpoints and the full run in D:\XERON-DATA\stt-hi-cv27-optimized-run-001 untouched.
9. Keep docs/AI_HANDOFF.md updated (one copy, in docs/). If you cannot edit it, give the full text to paste.

Communication: simple Hinglish, technical terms in English. Small milestones. For code: objective, why, exact paths, complete code for new files as "File: path" plus a plain code block (never inside PowerShell here-strings, no nested code fences), exact PowerShell commands, expected output, likely errors, honest results, and an exercise when useful. At each milestone give changed files, test results, typecheck status, known issues, the exact next task, updated handoff text and a short prompt for another AI.

Current state (reported, not re-verified): API 119 tests and AI-engine 71 tests passed; typecheck for API, web and contracts and the web production build passed; web lint is blocked by a TypeScript 7 and typescript-eslint incompatibility. Implemented: loopback API, SQLite tasks, deterministic intents (incl. Devanagari greetings), confirmation-gated launch of Calculator, Notepad and File Explorer, confirmation-gated file and empty-folder operations under the user directory, local memory (add, list, confirmed delete), persistent chat sessions, a voice-first dashboard with a centered animated avatar, browser push-to-talk (six seconds, transcript only inserted for review, never auto-sent), POST /api/v1/voice/transcribe (at most 1 MiB, Python worker without a shell), an optional local Windows System.Speech voice with a stop endpoint (off by default), and an experimental hands-free voice loop. Not verified in real use: browser microphone, audible playback, hands-free loop and wake phrase.

STT (from scratch): CTC model with two stride-2 Conv1D layers and a bidirectional GRU, 138,986 parameters, Common Voice Hindi v27 (CC0, 4,899 train, 2,822 dev, 3,402 test, official splits untouched). Pilot: CER 99.4%, blank collapse. Overfit test on 8 fixed clips: loss 10.50 to 0.59 and CER 106.6% to 23.7%, so the model can learn. Held-out 8 dev clips: CER 84.38%, WER 100%. A full CPU run is in progress (two threads, feature caching); its quality is unknown. Select checkpoints on dev and use the test split once. Raw versus per-utterance CMVN comparison was started and stopped; its artifacts are not results.

Intent model: small Transformer, 74,958 parameters, 14 intents: validation 98.9%, unseen templates 35.9%, held-out real phrases 64.3%. It overfits; do not integrate it.

Not built: Android app (no SDK or Gradle on this machine), device pairing and sync, wake-word standby, own TTS, open-domain answers, calculator, reminders, local knowledge base, memory edit. Voice goal: an original deep, rich, mature male voice, calm and confident, no imitation of any copyrighted character or actor, and I will not provide my own or friends' recordings.

My priority: voice clarity, natural conversation and end-to-end voice behavior over elaborate UI; a simple voice-first interface.

Exact next task: help me manually verify the vertical slice (browser mic permission, transcript review, speak and stop) and record the real results; then plan the next STT step after the full run finishes (one idea to evaluate: restrict recognition to known command phrases by scoring each candidate with the CTC loss).

Start with a short Hinglish summary of what you understood and what you will do first.