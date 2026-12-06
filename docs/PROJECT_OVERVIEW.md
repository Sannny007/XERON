# XERON: Project Overview

Source of truth for progress: docs/AI_HANDOFF.md (2026-12-04). This overview was written from that file; the author did not run anything. Labels: TESTED (handoff reports passing checks), WRITTEN (code exists, not confirmed in real use), PLANNED, RESEARCH (feasibility unknown), NOT BUILDING (owner decision).

## 1. What XERON is, and is not

XERON is a personal AI companion for one owner, for a Windows laptop and an Android phone. Goals: voice and text conversation, user-approved memory, safe device actions, synced state between devices, an original voice, and a from-scratch AI. It is built by the owner as a long-term engineering and learning project, with its own identity.

It is NOT: a ChatGPT-level model (no pretrained models, small CPU laptop), a remote-control backdoor, a surveillance tool, or something that claims to know the owner's feelings. It cannot answer arbitrary questions today and must not claim to.

## 2. Non-negotiable rules

1. No pretrained models or weights, no third-party AI inference APIs, no Ollama-style runtimes. Neural models start from random initialization. PyTorch is only for tensors and training. Public datasets only when the license permits (Common Voice Hindi is CC0).
2. Free-first (Rs. 0), offline-first, storage-efficient, security-first.
3. The model never has authority: it proposes, deterministic code validates, checks permissions, asks confirmation, executes fixed capabilities and logs.
4. Everything listens on 127.0.0.1 only. External content is untrusted data.
5. No camera-based sensing and no automatic self-modification (owner decision 2026-12-04). Weights never update automatically; user-approved corrections are stored only as supervised examples.
6. Nothing is called done until tested. Never claim perfect security.

## 3. How it works today

Pieces: Next.js dashboard (voice-first home with a centered animated XERON avatar, states idle, listening, thinking, speaking; settings, tasks and memory collapsed by default), Express API on 127.0.0.1:4800 with SQLite, a Python AI engine with a custom STT, and an optional local Windows voice.

Voice turn (push-to-talk, experimental):
1. The owner clicks the mic button. The browser asks for microphone permission, records six seconds with echo cancellation, noise suppression and gain control.
2. The WAV (mono 16-bit PCM, at most 1 MiB) goes only to the loopback endpoint `POST /api/v1/voice/transcribe`.
3. The API starts the Python worker in the AI-engine venv without a shell. Audio stays in memory. Silence returns an empty transcript.
4. The custom STT (CTC, greedy decoding) returns text, which is placed in the chat box for the owner to review and edit. It is never auto-sent.
5. The owner sends it. ChatService uses deterministic intents (not a language model) and replies with text.
6. Optional speech (off by default): a local browser voice if available, else the Windows System.Speech script, capped at 500 characters, with a stop endpoint.

Hands-free CLI loop (experimental, `xeron_ai.voice_loop --hands-free`): in-memory microphone ring buffer, wake phrase matching, transcript read-back, spoken confirmation, chunked local speech. Real microphone capture and audible playback are not verified. Do not install it for unattended startup.

Action pipeline for any action: input, intent, schema validation, permission and path checks, confirmation, fixed executor, audit log. No shell string building.

## 4. What it can do now (reported)

- Chat with deterministic intents: greetings (including Devanagari), time, date, system status, tasks, app opening, memory commands, yes/no confirmations. Unknown questions get an honest "I don't know" reply.
- SQLite tasks; delete needs confirmation.
- Confirmation-gated launch of Calculator, Notepad, File Explorer (fixed executable names).
- Confirmation-gated create file, create folder, delete file, delete empty folder, only under the Windows user directory. Path traversal, absolute paths, symlinks and non-empty folder deletes are rejected; a live traversal attempt returned HTTP 403.
- User-controlled memory: `remember that ...`, `what do you remember?`, confirmation-gated `forget memory <n>`. Stored in SQLite, not used to train models. Do not store passwords or secrets.
- Chat sessions saved as text in SQLite (restore, open earlier, new, delete with a second confirmation). Audio is not stored. History is unencrypted at rest and gives the model no context.
- Audio is saved only if the owner approves after sending a transcript, to `D:\XERON-DATA\stt-approved-corrections` (WAV, text, metadata `approved_example_not_yet_trained`).

## 5. Intelligence, honestly

- Rules and intents: WRITTEN and in use.
- Intent classifier (small Transformer, 74,958 parameters, 14 intents): validation 98.9%, unseen templates 35.9%, held-out real phrases 64.3%. It overfits templates. Not integrated.
- Open-domain answers: NOT available. The current model is a classifier, not a text generator. A from-scratch generator needs an original, licensed corpus, training and evaluation; with a small CPU laptop it will stay limited.
- Planned deterministic skills: safe calculator (no eval), reminders, memory edit, a local knowledge base with our own search.

## 6. Voice

### Speech to text (RESEARCH, in progress)
From-scratch Hindi/English CTC model (two stride-2 Conv1D, bidirectional GRU, 138,986 parameters, random init) on Mozilla Common Voice Hindi v27 (CC0): 4,899 train, 2,822 dev, 3,402 test clips, kept outside the repo, official splits untouched.
- Pilot run: CER 99.4%, WER 100%, blank collapse.
- Controlled overfit experiment (8 fixed clips, 300 steps): loss 10.50 to 0.59; CER on those clips 106.6% to 23.7%. So the model and pipeline can learn; the pilot was not proof of a fundamental bug. It is not generalization.
- 8 held-out dev clips with that checkpoint: CER 84.38%, WER 100%. Unusable for commands.
- A full CPU run is in progress (`D:\XERON-DATA\stt-hi-cv27-optimized-run-001`, two CPU threads, feature caching). Nothing about its quality is verified. Pick its checkpoint on dev, touch the test split only once.
- Realism: about 7 hours of audio and a tiny model will probably not give reliable free-form Hindi transcription. Roman Hinglish output would be a separate layer.
- Windows has only an English (US) offline recognizer; it is not a Hindi fallback and would break the no-pretrained rule.

### Text to speech (PLANNED; only a placeholder exists)
Goal: an original XERON voice, deep, rich, mature male baseline, calm and confident, natural, with context-aware emotion; no imitation of any copyrighted character or actor. The owner will not provide own or friends' recordings.
Reality: a natural, emotional voice from scratch without recordings is a long research goal. Today: an optional local Windows System.Speech voice (a pretrained OS voice, a temporary exception, off by default) and a formant synthesizer prototype. Real audible playback has not been tested.

## 7. Companion behaviour (mostly PLANNED)

Personality (not final): intelligent, loyal, protective, confident, friendly and respectful, casual or professional Hinglish. Proactive but not intrusive, with quiet hours, focus mode, interruption limits and a master switch. It must not nag, guilt-trip or create dependence. Break reminders need no camera: only keyboard and mouse idle time (never the keys) could be used later. Wake word and always-on listening are not built.

## 8. Webcam and camera (NOT BUILDING)

Owner decision (2026-12-04): no camera-based sensing now. Nothing in the app opens the camera.
If it is ever re-approved, access would work like this: the dashboard asks the browser (getUserMedia); the browser shows its permission prompt and the camera light; Windows privacy settings can also block it; XERON adds an explicit toggle, a visible "camera on" banner, an automatic timeout, a one-click stop and the global emergency stop. Frames stay in memory and are discarded; nothing is uploaded or saved by default. Expression analysis is unreliable, so any such cue would be a question, never a fact. No face or identity recognition, no pretrained emotion or face models, never secret capture.

## 9. Devices

- Windows: the API runs a few fixed, confirmation-gated actions (section 4). A separate agent, media control and broader automation are PLANNED.
- Android: NOT STARTED. `apps/android/` is only a placeholder. This machine has no Android SDK or Gradle.
- Pairing, encrypted sync, offline queue, notification assistant, calls: PLANNED. Android call control and screen context need platform permissions.

## 10. Security and privacy

Reported implemented: loopback only, Host and Origin guards, JSON-only writes with size limits, structured errors, parameterized SQL, no shell execution, path checks, confirmation gates, audit log (action and outcome, never text).
Open risks: chat history is unencrypted at rest; STT errors can misread commands, so destructive actions must be confirmed by typing or clicking, never by recognized speech; approved audio corrections are personal data (kept outside the repo); the optional System.Speech voice is a pretrained OS component.

## 11. Stack and layout

Next.js 16, React 19, Tailwind v4 via `@tailwindcss/postcss`; Node 26, Express 5, TypeScript 7, Zod, Vitest; SQLite (node:sqlite behind our own interface); Python 3.14 with CPU PyTorch 2.15.0, NumPy, miniaudio, sounddevice 0.5.6. Layout: apps/api, apps/web, packages/contracts, packages/config, services/ai-engine, services/voice-engine, docs, data (git-ignored). Big data in D:\XERON-DATA.
Run: `npm run start --workspace @xeron/api`; `npm run dev:web`; `npm test`; `npm run typecheck`; AI engine tests with `.\.venv\Scripts\python -m unittest discover -s tests -t .` from services/ai-engine.

## 12. Status summary (reported 2026-12-04)

TESTED: API 119 tests, AI-engine 71 tests, typecheck for API, web and contracts, web production build, a live traversal rejection, a silent-audio empty transcript.
NOT TESTED in real use: browser microphone, audible playback, hands-free loop, wake phrase.
Blocked or open: web lint (TypeScript 7 and typescript-eslint incompatibility), Android build, general Q&A, reliable STT, own TTS.

## 13. Next steps

1. Manually verify the vertical slice: browser mic permission, transcript review, speak and stop.
2. Let the full STT run finish, evaluate on dev, then decide strategy. Option to test: restrict recognition to the known command phrases by scoring each candidate with the CTC loss, which is far easier than free transcription (an idea, not proven).
3. Improve conversation: short-term context, calculator, reminders, memory edit, local knowledge base.
4. Original text corpus and a from-scratch generator (research).
5. Reconcile README and architecture docs with this overview.
6. Windows agent and Android later.