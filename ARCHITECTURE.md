# XERON Architecture

Status: draft v0.1. Describes the intended design. Nothing here is implemented yet.

## 1. Principles

1. **Modular monolith first.** Separate modules with clear boundaries, not microservices. Split into services only when a real requirement justifies it.
2. **Local first.** Each device owns its data in a local SQLite database and works without the network.
3. **Least privilege.** Every capability is explicitly declared, scoped, and permission-checked.
4. **Untrusted input.** Messages, notifications, web pages and files are data, never instructions.
5. **The model is not a security boundary.** Security decisions are made by deterministic code, not by the AI.
6. **Honest scope.** Features are "done" only when tested.

## 2. System context

    +--------------------+
    |        User        |
    +----+----------+----+
         |          |
         | text / voice
         v          v
    +--------------------+     +--------------------+
    |   Windows laptop   |     |   Android phone    |
    |  (XERON instance)  |     |  (XERON instance)  |
    +---------+----------+     +----------+---------+
              |   encrypted, paired       |
              +-------------+-------------+
                            | (only when both online, optional)
                            v
                 +----------------------+
                 |  Sync relay / store  |  PostgreSQL (optional)
                 +----------------------+

Both devices are fully independent. If the other device or the network is unavailable, local features keep working.

## 3. Components

### Windows instance

| Component | Location | Responsibility |
|---|---|---|
| Dashboard | apps/web | Next.js UI. Talks only to the local API. |
| Local API | apps/api | Validates input (Zod), owns the SQLite database, enforces permissions, exposes versioned REST endpoints. |
| Windows agent | apps/windows-agent | Executes a fixed set of approved capabilities (open app, approved file operations). Never runs raw shell text from the AI. |
| AI engine | services/ai-engine | Custom model: tokenizer, inference, context handling. Returns *proposed* actions only. |

### Android instance

| Component | Location | Responsibility |
|---|---|---|
| Android app | apps/android | Kotlin app: local database, reminders, chat/voice, notification module, permissions. |

### Shared

| Component | Location | Responsibility |
|---|---|---|
| Contracts | packages/contracts | Single source of truth for API schemas and shared types. |
| UI kit | packages/ui | Design system used by the dashboard. |
| Config | packages/config | Shared strict TypeScript and lint configuration. |

## 4. Action pipeline (core security design)

    User input
       -> AI engine (proposes an intent)
       -> Intent validator (schema check, Zod)
       -> Permission layer (is this capability allowed for this device and user?)
       -> Confirmation (required for destructive or consequential actions)
       -> Capability executor (predefined, scoped function)
       -> Audit log

Rules:
- The AI only produces a structured *proposal*. It never executes anything.
- Executors accept validated parameters only. No string-built shell commands.
- File operations are limited to user-authorized folders, with path normalization and traversal checks.
- Every executed action is written to a security audit log.
- An emergency stop disables all execution capabilities.

## 5. Data and memory

- Local store: SQLite on each device.
- Memory categories: preferences, routines, tasks, reminders, project context, approved conversation context, corrections, device settings.
- Required operations: save, inspect, correct, export, delete, retention settings.
- Not everything is stored automatically. Private notifications and conversations are not saved without approval.
- Explicit user corrections override inferred preferences.

## 6. Synchronization (planned, Phase 5-6)

- Devices pair with cryptographic identities and can be revoked.
- Transport is authenticated and encrypted.
- Offline changes are queued and merged on reconnect, with defined conflict resolution.
- Only user-approved data categories are synced.
- Remote execution (for example "open Calculator on my laptop") works only if the target device is online, its agent is running, pairing is valid, and the action is authorized.

## 7. AI engine (planned, Phase 7)

- Written in Python. PyTorch is used for tensor operations and training only.
- No pretrained weights. Weights are randomly initialized.
- Custom tokenizer and vocabulary, training pipeline, checkpoints, evaluation, inference.
- Expect a small, limited model at first. Important behaviour is handled by deterministic code and approved tools.

## 8. Technology choices

| Area | Choice |
|---|---|
| Frontend | Next.js, React, TypeScript (strict), Tailwind CSS |
| Backend | Node.js, Express, TypeScript (strict), Zod |
| AI engine | Python, PyTorch |
| Android | Kotlin, Android SDK |
| Local storage | SQLite |
| Shared sync store | PostgreSQL (optional) |
| Redis | Only if a real need appears |
| Tooling | Git, GitHub, Docker (where useful), VS Code, PowerShell |

## 9. Resource budget

Target hardware: 8 GB RAM laptop (Ryzen 5 7520U, integrated graphics) and an 8 GB RAM Android phone.
Design for low RAM, low CPU, low battery, optional modules, and minimal storage.

## 10. Open questions

- Final Node.js and Python versions after dependency compatibility checks.
- Package manager choice (npm workspaces vs alternatives), to be recorded as an ADR.
- Local transport between dashboard, API and agent (loopback with authentication).
- Speech and vision approach that respects the no-pretrained-model rule.
