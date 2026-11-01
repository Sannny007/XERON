# XERON Threat Model

Status: draft v0.1. Nothing described as a mitigation is implemented yet.
No system is perfectly secure. This document lists what we protect, what we assume, and what we test.

## 1. Scope

In scope: the local API, dashboard, Windows agent, Android app, AI engine, local databases, device pairing, synchronization and the notification module.
Out of scope for now: a fully compromised operating system, physical hardware attacks, nation-state attackers, and third-party app internals (for example WhatsApp encryption, which XERON never bypasses).

## 2. Assets (what we protect)

| Asset | Why it matters |
|---|---|
| User memories and preferences | Personal and private data |
| Notification content and previews | May contain private messages |
| Device identity keys and pairing secrets | Allow impersonating a device |
| Authorized folder list and files | Prevent unwanted file access or deletion |
| Execution capabilities (open app, file operations) | Prevent unwanted actions on the laptop or phone |
| Audit logs | Evidence of what happened |
| Model checkpoints and training data | May contain personal data |

## 3. Actors

| Actor | Description |
|---|---|
| Owner | The legitimate user |
| Malicious web page or app on the same machine | Tries to call the local API |
| Malicious message, notification or file | Contains text meant to manipulate the AI (prompt injection) |
| Network attacker | On the same Wi-Fi, tries to sniff, replay or impersonate a device |
| Lost or stolen device | Attacker has physical access to one device |
| Buggy XERON component | Our own mistakes, including AI model mistakes |

## 4. Trust boundaries

1. Internet or LAN to a XERON device (sync and remote execution traffic).
2. Browser or any local process to the local API (loopback is not automatically trusted).
3. AI engine output to the action pipeline (model output is a proposal, never a command).
4. Action pipeline to the capability executors (only predefined, scoped functions).
5. External content (notifications, messages, web pages, files) to the AI context (always untrusted data).
6. Android app to other apps and the OS (permissions granted by the user).

## 5. Threats and planned mitigations

| ID | Threat | Category | Planned mitigation |
|---|---|---|---|
| T1 | A web page or local process calls the local API without the user knowing | Spoofing | Bind to loopback only, require an authentication token, check Origin and Host headers, strict CORS |
| T2 | Prompt injection: text in a message, notification or web page tries to make the AI run an action | Elevation of privilege | AI output is only a structured proposal; schema validation; permission layer; confirmation for consequential actions; external content marked as untrusted data |
| T3 | Command injection through a file name or parameter | Tampering | No shell string building; fixed executables with argument arrays; Zod validation |
| T4 | Path traversal or access outside authorized folders | Information disclosure, tampering | Path normalization, allow-list of folders, reject symlink escapes, tests with malicious paths |
| T5 | Fake device pairs with the owner's device | Spoofing | Cryptographic device identities, pairing with a short-lived code confirmed on both devices |
| T6 | Network attacker sniffs, replays or modifies sync traffic | Information disclosure, tampering | Authenticated encryption, nonces and timestamps against replay, key rotation |
| T7 | Lost or stolen device exposes memories or keys | Information disclosure | OS-protected key storage, encrypted local data where feasible, device revocation, emergency stop |
| T8 | Private notification content is stored or relayed without consent | Information disclosure | Per-app permissions, no automatic storage, relay only when the user enabled it, short retention |
| T9 | Dependency with malicious or vulnerable code | Tampering | Few dependencies, justify each one, lockfiles, review updates, audit checks once online |
| T10 | Flooding the local API or agent | Denial of service | Rate limiting, request size limits, timeouts |
| T11 | Secrets committed to Git | Information disclosure | .gitignore rules, no secrets in code, secret scanning before the first push |
| T12 | Silent camera or microphone use | Information disclosure | Explicit opt-in, visible indicator, easy revoke, no raw image storage by default |
| T13 | Audit log tampering or loss | Repudiation | Append-only logging design, log integrity checks, no secrets inside logs |
| T14 | The AI model makes a wrong or unsafe suggestion | Elevation of privilege | Model is never the final authority; deterministic validation for important tasks; user confirmation |

## 6. Security principles

- Least privilege and explicit, scoped capabilities.
- Deny by default; allow-lists, not block-lists.
- Confirmation before destructive or consequential actions.
- Emergency stop that disables all execution at once.
- Fail closed: if a check cannot be completed, the action is refused.
- Structured errors that do not leak internal details.

## 7. Known limitations (honest scope)

- Android apps may not expose full message text or attachments; XERON never bypasses encryption or app security.
- A compromised operating system or rooted device can defeat most app-level protections.
- Prompt injection can be reduced, not eliminated; this is why the model has no direct execution power.
- Facial expression analysis is not reliable evidence of emotion.

## 8. Verification plan

- Unit tests for the permission layer, path handling and input validation.
- Abuse-case tests: malicious paths, oversized input, injected text, replayed messages.
- Pairing and revocation tests.
- Review this document at every milestone and when a trust boundary changes.
