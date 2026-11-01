# XERON

XERON is a secure, offline-first, dual-device personal AI companion for **Windows** and **Android**.
It is inspired by the idea of JARVIS, but it is a real engineering project with real limits.

> **Status: Milestone 1 (repository foundation).**
> No application code exists yet. Nothing below is claimed as working until it is built and tested.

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

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md)
- [docs/adr/](docs/adr/)
- [docs/security/](docs/security/)

## License

Not decided yet.
