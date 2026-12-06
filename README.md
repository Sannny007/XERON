# XERON

XERON is a secure, offline-first, dual-device personal AI companion for **Windows** and **Android**.
It is inspired by the idea of JARVIS, but it is a real engineering project with real limits.

> **Current status:** local API/SQLite, task and user-controlled memory features, limited confirmation-gated Windows actions, a Tailwind dashboard, and experimental local voice code exist. Core chat commands now accept English, Hinglish, and common Devanagari phrases. The custom model is not a general answer generator; speech recognition and wake-word behavior are not yet reliable, and Android is still a placeholder.

## Goals

- Voice and text interaction (local processing preferred).
- User-controlled memory: save, inspect, correct, export, delete.
- Each device (Windows, Android) works independently and offline where technically possible.
- Selected data (approved memories, preferences, reminders, tasks) syncs securely when both devices are online.
- Scoped, permission-checked automation on Windows and Android.
- A custom AI model trained from random initialization (no pretrained weights).

## Hard constraints

| Constraint | Meaning |
|---|---|
| Budget | Rs. 0 target. No mandatory paid APIs or subscriptions. |
| AI | No pretrained models, no third-party AI inference APIs, no Ollama. Tokenizer, architecture, training and inference are written in this repo. |
| Security first | The AI model is never the final authority for security decisions. It cannot run arbitrary shell commands. |
| Offline first | Core features must work without internet. Sync is optional. |
| Honesty | No fake features. A mockup is never presented as a working feature. |

## Repository layout

    XERON/
      apps/
        web/             Next.js dashboard (TypeScript, Tailwind)
        api/             Local backend (Node.js, Express, TypeScript, Zod)
        windows-agent/   Windows agent with scoped execution permissions
        android/         Native Android app (Kotlin)
      services/
        ai-engine/       Custom AI engine (Python, PyTorch for tensors only)
      packages/
        contracts/       Shared API schemas and types
        config/          Shared lint / TypeScript / tooling configuration
        ui/              Shared design system components
      docs/
        architecture/    Architecture documents
        adr/             Architecture Decision Records
        security/        Threat model and security docs
      infrastructure/    Docker and deployment files (only where useful)
      scripts/           Development helper scripts

## Roadmap

1. Repository foundation (current)
2. Local core: backend, dashboard, local database, settings, tasks, memory foundation
3. Windows agent
4. Android application
5. Device pairing
6. Offline synchronization
7. Custom AI brain
8. Voice
9. Companion intelligence
10. Notification assistant
11. Advanced automation
12. Testing and optimization

## Development environment (verified)

Node.js v26.12.1, npm 11.16.0, Python 3.14.0, Git 2.54.0, VS Code 1.143.1, PowerShell 7.6.9.
Python 3.14 and Node 26 compatibility with AI and tooling dependencies will be evaluated before packages are installed.

## Voice-only mode (experimental)

The dashboard is optional. Start the local API in one terminal:

    npm run start --workspace @xeron/api

Then start the microphone assistant in another:

    Push-Location services\ai-engine
    & .\.venv\Scripts\python.exe -m xeron_ai.voice_loop --hands-free

Say “Hey XERON” to begin a turn. XERON reads the transcript back and requires a spoken “haan” before sending it. Audio is held in memory and is not saved. Local speech output selects an installed Hindi (`hi-IN`) Windows voice and fails clearly if one is unavailable. Use headphones to reduce voice feedback into the microphone. Press Ctrl+C to stop the listener.

This mode is not ready for unattended startup: the current from-scratch STT has failed held-out accuracy checks, so it may miss the wake phrase or misunderstand speech. Do not rely on it for unsupervised actions until the model is retrained and tested with the owner’s microphone.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md)
- [docs/adr/](docs/adr/)
- [docs/security/](docs/security/)

## License

Not decided yet.
