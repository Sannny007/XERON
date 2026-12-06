# XERON: AI Handoff (read this first)

Last updated: 2026-12-04
Audience: any AI assistant or developer continuing this project.

## 1. Rules for the next AI

1. Do not restart planning. Continue from the status in section 8 and verify it first.
2. Never assume a file or folder exists or sits in the right place. Ask the owner for command output (a Test-Path list, git status, test results) before continuing.
3. Do not change finalized requirements silently. Ask before changing an ADR (docs/adr).
4. No pretrained models or weights, no third-party AI inference APIs, no Ollama. The model starts from random initialization. PyTorch is only for tensors and training. Any speech or vision model must also be our own.
5. No mandatory paid APIs or subscriptions. Budget target is Rs. 0. Prefer few, justified dependencies.
6. Never claim a feature works until it was built and tested. Keep three labels: tested (command output seen), written (code given, not confirmed), planned.
7. The AI model is never the final authority for security. Deterministic code validates, checks permissions, asks confirmation for consequential actions, and writes the audit log.
8. Be honest about limits. A custom model on this hardware will be small. Do not promise ChatGPT-level answers or "answer everything".
9. Teach in Hinglish, keep technical terms in English, explain why, give small milestones and exercises, review the owner's code honestly.
10. Show code as "File: path" plus a plain code block to paste in VS Code. Do not wrap code inside PowerShell here-strings. Use PowerShell only for commands to run. Do not nest code fences inside one block (the chat copy box breaks).
11. Build backend and frontend side by side so something visibly runs at each step.

## 2. Project

XERON is a secure, offline-first, dual-device (Windows laptop and Android phone) personal AI companion, inspired by JARVIS but with its own identity. Goals: text and voice chat, user-controlled memory, scoped automation, device sync, a custom AI model, and the assistant's own voice (male and female, deep and metallic style, never copying any actor or character). Personal use first. Desired personality: intelligent, loyal, protective, confident, proactive but not intrusive (not final).

## 3. Owner

Full-stack developer (HTML, CSS, JS, TypeScript, React, Next.js, Tailwind, Node, Express, Zod, MongoDB, PostgreSQL, Redis, Git, Docker, Three.js, GSAP, Java, basic DSA). Learning OS fundamentals and Python for generative AI. Wants to learn system design, advanced backend, AI/ML, Android, Windows internals and security through this project. Writes in Hinglish. Limited mobile data earlier; internet is now available but stay frugal.

## 4. Environment (verified)

Windows 11, HP laptop 15-fc0xxx, AMD Ryzen 5 7520U (4 cores, 8 threads), 8 GB RAM, integrated graphics. Android phone: Vivo V60e, 8 GB RAM. Project on D:\XERON. Node v26.12.1, npm 11.16.0, Python 3.14.0, Git 2.54.0, VS Code 1.143.1, PowerShell 7.6.9. npm packages installed: express 5.3.0, zod 4.6.7, typescript 7.0.2, tsx 4.23.15, vitest 5.1.2, @types/node, @types/express. node:sqlite exports both Database and DatabaseSync on this Node. Python venv at services/ai-engine/.venv (CPU PyTorch install was requested, confirm with import torch). npm blocks install scripts by default (esbuild left unapproved, works).

## 5. Architecture and decisions

Modular monolith (ADR-0001). Local-first SQLite, optional PostgreSQL sync later (ADR-0002). The model proposes, deterministic code decides (ADR-0003). Custom model, no pretrained weights (ADR-0004). node:sqlite behind our own small interface (ADR-0005). npm workspaces (ADR-0006). Voice: temporary OS voice only as an optional placeholder (ADR-0007); own voice engine in stages (ADR-0008); intent model v0 (ADR-0009). ADRs 0001-0004 were created in Milestone 1; 0005-0009 were provided in chat, confirm they exist in docs/adr. Threat model: docs/security/THREAT_MODEL.md. Design system: docs/architecture/DESIGN_SYSTEM.md. Contribution rules: CONTRIBUTING.md.

Request flow: dashboard -> Next.js rewrite -> Express API (host and origin guards, JSON only, size limit) -> routes -> ChatService (brain.interpret -> exhaustive switch over allowed intents -> confirmation for delete -> repository -> audit log).

## 6. Repository layout

apps/api (Express, TypeScript: config, errors, app, server, db, modules: brain, chat, tasks, audit), apps/web (Next.js 16 + Tailwind dashboard), packages/contracts (shared Zod schemas), packages/config (tsconfig base), services/ai-engine (Python: xeron_ai tokenizer, dataset, model, train, predict; tests; corpus), services/voice-engine (voice_lab.py formant synthesizer, prompts.py, slice_recording.py), docs, data/ (git-ignored: xeron.db, audit.log). Voice recordings and checkpoints are git-ignored.

## 7. How to run and test

- API: `npm run start --workspace @xeron/api` (127.0.0.1:4800)
- Dashboard: `npm run dev:web` (127.0.0.1:3000, must show a Local line with 127.0.0.1 only)
- JS/TS checks: `npm run typecheck` and `npm test` from D:\XERON
- AI engine, from services/ai-engine: `.\.venv\Scripts\python -m unittest discover -s tests -t .`, then `.\.venv\Scripts\python -m xeron_ai.train`, then `.\.venv\Scripts\python -m xeron_ai.predict "time kya hai"`
- Experimental voice loop: start the local API, then from services/ai-engine run `.\.venv\Scripts\python -m xeron_ai.voice_loop`; add `--speak` to opt in to the temporary local Windows voice.
- Voice lab, from services/voice-engine: `..\ai-engine\.venv\Scripts\python voice_lab.py --voice deep --effect metal --play`
- Syllable recordings: `slice_recording.py --list`, then `--pack <name> --block <n> --input recordings\blockN.wav`

## 8. Status (be honest)

Verified in the latest implementation pass (2026-12-04):
- `npm test`: 100 tests passed across 12 API test files.
- `npm run typecheck`: API, web and contracts workspaces passed.
- `npm run build --workspace web`: production build passed; Tailwind styles are visibly applied in the browser.
- Local chat returned an honest unknown-answer response. A confirmed traversal attempt was rejected with HTTP 403 before touching files.
- The browser home screen is voice-first and centered on XERON; settings and task controls are collapsed by default.

Implemented, with a limited scope:
- Loopback API, SQLite tasks, and deterministic task/time/system intents. Task deletion remains confirmation-gated.
- Browser push-to-talk records six seconds only after a click. STT output needs review; held-out evaluation was CER 84.38% / WER 100%.
- Optional local Windows system voice and a stop endpoint. Real audible playback has not been tested.
- Added a UI-independent `--hands-free` voice loop with a local in-memory microphone ring buffer, wake phrase matching, transcript read-back, spoken confirmation, and local TTS chunking. Unit tests cover the state flow, but real microphone capture and audible playback are not verified; do not install it for unattended startup yet.
- The running API on port 4800 returned health `200` but `/api/v1/chat/sessions` returned `404`, showing that process is older than the session-history code. The voice loop explicitly warns and continues without saved sessions when that endpoint is missing; restart the API to enable history.
- Confirmation-gated launch of Calculator, Notepad, and File Explorer.
- Confirmation-gated file/folder creation and file/empty-folder deletion under the Windows user directory. No recursive folder delete.
- User-controlled local memory: explicitly add, list, and confirmation-delete saved facts; it does not automatically train the model.
- Chat sessions now persist sent user/assistant text in local SQLite; the dashboard restores the active session, can open earlier sessions, start a new one, and delete a session after a second confirmation. Audio is not stored. Chat history is unencrypted at rest and does not provide model context: replies still come from the deterministic intent handler.

Not complete:
- Open-domain/general answers. The current custom model is an intent classifier, not a text generator. The owner reconfirmed no pretrained weights or third-party inference; a useful from-scratch answer model needs an original corpus, training, and evaluation.
- Current custom STT pilot result on 200 Common Voice Hindi dev clips: CER 99.44% / WER 100%. The local Common Voice corpus is CC-0 with 4,899 training and 2,822 dev clips. A full-corpus CPU run was attempted but stopped before its first epoch/checkpoint; do not use its output.
- Wake-word/always-on listening, reliable STT, XERON's own TTS, broad Windows automation, media playback, Android app, calls, pairing/sync, and indexed local knowledge search.
- Android build validation is blocked because this machine has no Android SDK or Gradle; the Android app directory is still a placeholder.
- `docs/PROJECT_OVERVIEW.md` is absent, and the README/architecture overview still contain older status claims. Prefer the live source and this handoff until those documents are reconciled.

### AI Engine Intent Model v0 Training Results (2026-12-03)

- PyTorch CPU verified: 2.15.0+cpu
- Training completed successfully.
- 14 intents.
- 6,190 training examples.
- 74,958 trainable parameters.
- Seed: 1337.
- Best validation accuracy: 98.9%.
- Unseen-template test accuracy: 35.9%.
- Held-out real user phrase accuracy: 64.3%.
- Python tests: 13 passed.
- Checkpoint and tokenizer generated under:
  services/ai-engine/checkpoints/intent-v0/
- Basic predictions verified for time, greeting, add task,
  delete task and unknown intent.

Important finding:
Validation accuracy is much higher than unseen-template accuracy.
The model currently overfits synthetic training patterns.
Do not integrate into the API yet.

Next task:
Improve real-world intent generalization by expanding natural
user phrases and improving synthetic templates. Retrain and
evaluate before API integration.

Known pitfalls seen so far:
- Typos from retyping code (missing colon, hostName vs hostname, path vs patch, http.server). Prefer copy and paste, then run typecheck.
- Files created in the wrong folder, a wrong extension (.json1), and empty code blocks that were not copied. Use a Test-Path checklist.
- Pasting multi-line if/else into PowerShell breaks it. Give single commands.
- Next.js dev server must bind to 127.0.0.1 (script uses -H 127.0.0.1), otherwise the proxy is reachable from the LAN.
- Load PyTorch checkpoints only with weights_only=True.

## 9. Branches (merge state unknown, confirm with git log --all --graph)

main (Milestone 1), feat/tasks-foundation, feat/sqlite-persistence, feat/xeron-chat, feat/web-nextjs-tailwind, feat/ai-engine-intent-v0, feat/voice-lab-v0, feat/voice-deep-and-recording. Git identity in the repo is a temporary local one (XERON Dev). The owner will create a new GitHub account and must set the real name and email before the first push.

## 10. Next steps, in order

1. Fix and finish the AI engine intent v0 (file placement, tests, training, read both accuracies, owner adds real phrases to corpus/user_phrases.jsonl).
2. Verify everything delivered with typecheck, tests and the manual dashboard checklist. Update section 8 labels from the real results.
3. Serve the intent model as a local service on 127.0.0.1; the API asks it to propose an intent with a confidence, rules validate, fall back to rules when unsure.
4. Voice: listen to and tune the vowels, record syllable blocks with the owner's own voice, build the syllable synthesizer, add /api/v1/speak, then remove the OS voice placeholder.
5. Brain v1 remaining: safe calculator (no eval), local knowledge base with our own search, and memory correction/edit support. Explicit save, inspect, and confirmed delete are implemented.
6. Merge branches through the pull-request checklist in CONTRIBUTING.md.
7. Later phases: Windows agent, Android app, pairing, sync, notification assistant.

## 11. Open decisions

- Whose voice is recorded (the owner's own, or someone with written consent; template in docs/voice/consent-template.md). The female voice needs a second person.
- Microphone input: build a local recording studio (recommended), or consciously accept online browser recognition (breaks offline and no-third-party rules, not default), or skip.
- Final personality and branding.
- New GitHub account and commit identity.

## 12. Security and privacy rules

Everything listens on 127.0.0.1 only. External content (messages, web pages, files) is untrusted data. Validate every input with Zod. Parameterized SQL only. No arbitrary shell execution. Destructive actions need confirmation. The audit log stores action types and outcomes, never message text. Voice recordings, databases and checkpoints are personal data and never committed. Never claim perfect security.


### Voice Engine: Microphone and Audio Features

Status: Basic prototype working; automated tests passing.

- Microphone capture tested successfully using sounddevice.
- Audio captured in RAM only; no audio recording saved to disk.
- Input microphone sample rate: 44100 Hz.
- Audio converted to 16000 Hz.
- Custom log-Mel feature extraction implemented.
- Feature output: 398 frames × 40 Mel bands for the 4-second microphone test.
- Automated tests: 4 passed.
- Test file: services/voice-engine/test_audio_features.py
- Feature file: services/voice-engine/audio_features.py
- Current limitation: resampling uses linear interpolation without proper anti-aliasing.
- Experimental STT exists in the later training and voice-loop milestones; it is not reliable enough for unreviewed commands.
### Voice Engine: Audio Pipeline

Status: Anti-aliased resampling implemented; automated tests passing.

- Microphone capture works through sounddevice.
- Audio is processed in memory; no recording is saved.
- Microphone input tested at 44100 Hz.
- Target sample rate: 16000 Hz.
- Custom log-Mel feature extraction: 40 bands.
- Four-second capture previously produced 398 × 40 features.
- Resampling upgraded from linear interpolation to NumPy-only windowed-sinc filtering with a Kaiser window.
- No additional dependency installed.
- Automated audio tests: 9 passed.
- High-frequency alias suppression test passed.
- Files:
  - services/voice-engine/audio_features.py
  - services/voice-engine/test_audio_features.py
  - services/voice-engine/mic_test.py

Known limitations:
- Real microphone pipeline must be retested after the resampling change.
- The later experimental STT model and push-to-talk loop are documented below; recognition accuracy remains unsuitable for unreviewed commands.
- Current features alone are not a transcription system.

Next task:
Manually validate microphone capture through the experimental voice loop, then improve held-out STT accuracy before relying on voice commands.


### Voice Loop Compatibility Checkpoint - 2026-12-06
- Restored shared voice-loop helpers for the local WAV transcriber:
  `load_recognizer`, `transcribe_audio`, `audio_is_silent`, wake and stop
  phrase helpers, speech chunking, chat-session creation, and approved-example saving.
- Restored manual and hands-free loop review/confirmation behavior.
- Verified the complete AI-engine suite: 71 tests passed.
- Browser microphone, real audible playback, and held-out Hindi recognition
  remain unverified and are still not suitable for unreviewed commands.

### STT Training Integration
- Added xeron_ai/train_stt.py.
- Training uses randomly initialized STTModel, AdamW optimizer,
  CTC loss and gradient clipping.
- Tokenizer is built from train.tsv transcripts only.
- Train/dev datasets load Common Voice Hindi clips.
- Invalid CTC alignments are skipped safely.
- Checkpoints are saved outside the repository.
- Smoke test: PASSED.
- Model parameters: 138,986.
- Training loss: 8.5862 (4 samples).
- Validation loss: 6.6645 (2 samples).
- Skipped samples: 0.
- Artifacts: D:\XERON-DATA\stt-hi-smoke.
- Full training: NOT STARTED.
- Next task: Run controlled 200-train / 40-validation sample pilot,
  then implement CER evaluation before full training.


  STT EVALUATION CHECKPOINT - 2026-12-03

Completed:
- Added evaluate_stt.py for greedy CTC decoding and CER/WER evaluation.
- Added test_stt_evaluation.py.
- Evaluation unit tests: 6/6 passed.
- Evaluated stt-hi-pilot on 40 Common Voice Hindi dev samples.
- CER: 99.41%.
- WER: 100.00%.
- No CTC samples skipped.
- Model predictions mostly collapsed to the Devanagari danda character.
- Pilot is not suitable for live transcription or API integration.

Next task:
- Inspect stt-hi-pilot/metrics.csv.
- Diagnose blank/token collapse and training progress.
- Decide whether training configuration or implementation needs correction.
- Do not integrate STT into the API yet.
- Preserve existing voice-engine files and current TTS settings.


### Controlled STT Overfit Experiment - 2026-12-04

- Added `xeron_ai/overfit_stt.py`; existing model, training code, and checkpoints are unchanged.
- The experiment uses a seeded, fixed selection of 8 train-split clips and repeats the same batch without shuffling.
- It refuses to overwrite an existing output directory and confines artifacts to `D:\XERON-DATA\stt-hi-overfit-test`.
- Feature statistics, finite/nonzero gradient checks, decoded predictions, loss history, selected clip metadata, and a final checkpoint are recorded.
- The first launch stopped before training because the Windows console could not print Hindi using cp1252. Its partial files were preserved in the output root; the script now configures UTF-8 output.
- Successful 300-step run: `D:\XERON-DATA\stt-hi-overfit-test\run-001`; seed 1337; eight exact clip paths/transcripts are recorded in `selection.json`.
- Train-batch CTC loss fell from 10.4989 to 0.5858. Greedy transcript CER/WER across those same eight clips changed from 106.59%/100.00% at step 0 to 23.65%/65.71% at step 300. Predictions improved but remain imperfect; this is not evidence of usable generalization.
- Feature statistics: min -23.0259, max 0.8198, mean -11.3705, standard deviation 4.0301. First-step gradient norm was finite and nonzero (16.4585).
- Six focused tests passed. No full-dataset training was run.
- Interpretation: the randomly initialized model and training pipeline can learn this fixed subset; the earlier blank-collapse pilot does not by itself establish a fundamental model bug. Next: plan a bounded larger-subset training strategy and its resource limits before running it. Do not start full-dataset training or integrate STT into the API.
- Owner priority (2026-12-04): prioritize voice clarity, natural conversation style, and end-to-end voice behavior over elaborate UI. Keep the interface simple, with a centered animated XERON character and clear idle/listening/thinking/speaking states. Do not add camera-based sensing or automatic self-modification.
- Added `xeron_ai/compare_stt_features.py` to compare raw log-Mel features with per-utterance CMVN on fixed 8-sample train/dev subsets. Its three tests and the six overfit tests passed (9 tests total in the combined run); Pylance reported no diagnostics or syntax errors for the comparison script.
- The comparison was started, then stopped at raw step 1 when the owner supplied updated instructions to prioritize a usable vertical slice. Its incomplete artifacts under `D:\XERON-DATA\stt-hi-overfit-test\cmvn-comparison` are preserved and must not be treated as results.
- Evaluated the 8-clip overfit checkpoint on 8 official dev clips: CER 84.38%, WER 100.00%. This checkpoint is not suitable for voice commands or live conversation.
- Current voice state: the dashboard now has a local six-second push-to-talk control that sends PCM WAV only to the loopback API for custom STT. The transcript is placed in the chat input for review before sending. Wake-word standby, Android, and device actions are not implemented.
- Next milestone: manually validate browser microphone permission and transcript review. Keep confirmation enabled because held-out STT accuracy is poor; do not connect calls or destructive actions to recognition.

### Experimental Push-to-talk Voice Loop - 2026-12-04

Status: CLI and browser push-to-talk paths are written and unit-tested; real microphone capture and spoken playback have not been tested in this verification.

- Added `xeron_ai/voice_loop.py`. Start the API first, then from `services/ai-engine` run `.\.venv\Scripts\python -m xeron_ai.voice_loop`. It defaults to a six-second capture; `--seconds` accepts 0.5–10 seconds.
- The CLI checks the local API health endpoint, captures audio in memory, previews the experimental STT transcript, and requires explicit confirmation or editing before sending text to the existing chat API. `n`/Enter discards the turn.
- Replies are displayed as text by default. `--speak` opts in to the existing temporary local Windows voice. The import in `apps/api/src/server.ts` was corrected to the existing `task.sql.repository.js` module so the API typechecks.
- Added `sounddevice>=0.5,<1` to the AI-engine requirements and installed version 0.5.6 in its venv. This confirms the Python package import only; it does not confirm microphone hardware access.
- Added `POST /api/v1/voice/transcribe`, which accepts at most 1 MiB of mono 16-bit PCM WAV and invokes the local AI-engine venv without a shell. The Python worker reads audio from stdin, keeps it in memory, and emits UTF-8 JSON. Silence is returned as an empty transcript rather than fabricated words.
- The chat panel records six seconds only after the user clicks its mic button, enables browser echo cancellation/noise suppression/automatic gain control, and inserts the local transcript for review/editing. It never auto-sends recognized text. Replies use a local browser voice when available; otherwise the optional toggle uses the existing local Windows `System.Speech` script. The toggle remains off by default, speech is capped at 500 characters per call, and a stop endpoint cancels local playback.
- Restored Tailwind v4 processing with `@tailwindcss/postcss` and an app-level PostCSS config. The home screen is now voice-first, with a centered breathing XERON avatar, listening/thinking/speaking states, and settings/tasks kept collapsed by default. The rendered browser page was visually checked.
- General Q&A is still limited: `services/ai-engine/xeron_ai/model.py` is an intent classifier, not a text generator, and `ChatService` still uses deterministic intents for safe task/system actions. The owner reconfirmed the from-scratch/no-cloud policy; do not claim arbitrary-question answering is available until an original text generator is trained and evaluated.
- Added a confirmation-gated Windows launcher for Calculator, Notepad, and File Explorer. It uses fixed executable names without a shell; tests use an injected launcher and do not open desktop apps. Other Windows automation, media, Android, and phone calls are still not implemented.
- Added confirmation-gated create-file/create-folder/delete-file/delete-empty-folder commands, limited to paths under the Windows user directory. Path traversal, absolute paths, symlink targets, and non-empty folder deletion are rejected. The API tests use temporary directories and do not alter user files.
- Added user-controlled local memories with explicit `remember that ...`, `what do you remember?`, and confirmation-gated `forget memory <number>` commands plus a UI to inspect, save, and delete them. Memory text persists in local SQLite; it is not used to train model weights. Do not store passwords or secrets.
- Audio is not written to disk unless the user approves saving after a transcript has been sent. Approved examples go under `D:\XERON-DATA\stt-approved-corrections` with WAV, normalized transcript, and metadata marked `approved_example_not_yet_trained`. They are not yet integrated into training, and weights never update automatically.
- Validation: current root suite has 96 API tests passing; all workspace typechecks and the Tailwind production build pass. Browser rendering and an unknown-question response were exercised. A live confirmed path-traversal attempt returned 403 without touching files. The Python worker previously returned an empty transcript for silent audio. Real microphone capture and audible playback remain untested. Web lint was previously blocked by the repository's TypeScript 7 / typescript-eslint compatibility error.
- Pylance syntax checks passed. Its diagnostics still use `C:\Python314\python.exe` and report `sounddevice`/`miniaudio` unresolved; both are present in `services/ai-engine/.venv`, so select that interpreter in VS Code for accurate import diagnostics.
- A native Android build cannot be run in this environment yet: Android SDK and Gradle are absent, and `apps/android/` still contains only `.gitkeep`.
- The current checkpoint previously scored 84.38% CER / 100.00% WER on 8 held-out dev clips. Keep transcript confirmation enabled and treat this as an experimental demonstration, not reliable voice command recognition.

Next:
1. Define and evaluate a from-scratch text-generation model and approved training corpus; current data supports intent classification, not open-domain Q&A.
2. Click the browser mic, grant microphone permission, and verify transcript review; no physical microphone was used in automated verification.
3. Improve STT generalization against held-out data before relaxing transcript review or enabling consequential actions.
4. Implement wake-word standby and complete the native Windows/Android agents separately. Install Android Studio/SDK/Gradle before validating Android. Android call control and screen context require platform permissions.
5. Add short-term conversational context and user-approved memory/correction workflows. Approved corrections remain supervised examples; never silently modify code or model weights.

### Voice feasibility update - 2026-12-04

- The first full Common Voice run (`stt-hi-cv27-run-001`) stopped after about 31 minutes of wall time / 1,846 CPU seconds with an empty metrics file and no checkpoint. After optimizing resampling and adding optional feature caching, a new full run started at 17:00 in `D:\XERON-DATA\stt-hi-cv27-optimized-run-001` with two CPU threads, below-normal process priority, and feature caching. The machine has a Ryzen 5 7520U (4 cores), integrated Radeon graphics, and CPU-only PyTorch (`2.15.0+cpu`); no completed checkpoint or quality result is verified yet.
- Windows exposes one installed offline `System.Speech` recognizer, English (US) only. It is not a Hindi recognition fallback, and introducing it would also conflict with the project's no-pretrained-model constraint.
- The hands-free flow remains experimental: it uses the low-accuracy from-scratch Hindi checkpoint, and its real microphone capture, wake detection, and audible reply have not been verified. Keep transcript confirmation; do not enable unattended startup.
- The current brain is deterministic intent handling, not open-domain text generation. Under the existing no-pretrained/no-hosted-inference constraint and with no suitable Q&A training corpus, arbitrary-question voice conversation is not currently deliverable. Do not claim otherwise.
- Core deterministic intents now recognize common Devanagari greetings, time/date/status queries, task operations, app opening, memory commands, and yes/no confirmations. Added migration `0004_memory_insertion_order.sql` so numbered memory operations remain stable when timestamps collide. API tests: 119 passed; API typecheck passed.
- The stale API on port 4800 was restarted. Live health returned 200, `नमस्ते` returned the greeting intent, and the chat-session route responded. The temporary verification session was deleted; startup applied the additive migrations.
- STT preprocessing now caches Kaiser-sinc resampling phase weights and offers `train_stt.py --cache-features` to reuse decoded features across epochs. On 10 Common Voice clips, measured feature-loading time fell from 12.834s to 2.317s; the optional cache is estimated at roughly 0.5 GiB for the current train/dev manifests.
- The cached-training path completed a bounded one-batch smoke run (train loss 9.1997, validation loss 11.2837); its artifacts were deleted and it is not an accuracy result. Evaluate the full run on the untouched `test` split before selecting its checkpoint.
- Validation after these changes: 71 AI-engine unit tests passed and Pylance reported no diagnostics for the modified dataset/training modules. Workspace API tests (100) and typechecks also passed.