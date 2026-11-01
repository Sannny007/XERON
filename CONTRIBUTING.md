# Contributing to XERON

These rules apply to everyone who changes this repository, including the project owner.
The goal is a codebase that stays safe, readable and testable over a long time.

## 1. Core rules

1. **Small steps.** One change = one purpose. Prefer small, reviewable changes.
2. **Nothing is "done" until it is tested.** Do not describe a feature as working unless it was built and verified.
3. **No new dependency without a reason.** Every package must be justified in the pull request or an ADR (what it does, why it is needed, size, license, maintenance status).
4. **Respect the hard constraints** in README.md: Rs. 0 budget, no pretrained models, no mandatory paid APIs, security first, offline first.
5. **Never commit secrets.** No `.env` files, keys, tokens, certificates or personal data.
6. **Ask before changing a finalized architectural decision.** Record the change as an ADR.

## 2. Git workflow

- `main` is always in a working, reviewed state. No direct commits to `main` after the initial setup commit.
- Work happens on short-lived feature branches, merged through a pull request (even when working alone: review your own diff before merging).

### Branch naming

    feat/<short-description>      new feature
    fix/<short-description>       bug fix
    docs/<short-description>      documentation only
    chore/<short-description>     tooling, config, maintenance
    test/<short-description>      tests only
    refactor/<short-description>  no behaviour change
    security/<short-description>  security hardening or fixes

Examples: `feat/local-api-health-endpoint`, `docs/threat-model-v1`.

### Commit messages (Conventional Commits)

Format:

    <type>(<scope>): <summary in imperative mood>

    <optional body: what and why>

Types: `feat`, `fix`, `docs`, `chore`, `test`, `refactor`, `perf`, `security`, `build`, `ci`.
Scopes: `api`, `web`, `windows-agent`, `android`, `ai-engine`, `contracts`, `config`, `ui`, `docs`, `infra`.

Examples:

    docs(architecture): add initial architecture draft
    feat(api): add health check endpoint
    security(windows-agent): block path traversal in file open

Rules: summary under about 72 characters, imperative mood ("add", not "added"), one logical change per commit.

## 3. Pull request checklist

Before merging, confirm every item:

- [ ] The change has one clear purpose and a clear description.
- [ ] Tests were added or updated, and all tests pass locally.
- [ ] Lint and type checks pass (once tooling exists).
- [ ] No secrets, personal data, logs or large binaries were added.
- [ ] Inputs from outside the module are validated.
- [ ] No arbitrary command execution or unscoped file access was introduced.
- [ ] New dependencies are justified.
- [ ] Documentation was updated (README, ARCHITECTURE, ADR, security docs where relevant).
- [ ] The description states what was actually tested, and what was not.

## 4. Coding standards (summary)

### General
- Clear names, small functions, single responsibility, separation of concerns.
- Follow SOLID where it helps; avoid premature abstraction and premature microservices.
- Prefer clear code over clever code. Comments explain *why*, not *what*.
- Handle errors explicitly. Return structured errors; never leak internal details to the UI.

### TypeScript (api, web, contracts, ui)
- `strict` mode on. No `any` without a written reason.
- Validate all external input with Zod at the boundary (HTTP, files, IPC, sync).
- Shared types and schemas live in `packages/contracts`.
- ECMAScript Modules.
- Versioned APIs (`/api/v1/...`).

### Python (ai-engine)
- Type hints on public functions.
- Deterministic and reproducible training: fixed seeds, recorded configs.
- PyTorch only for tensor operations and training. Never load pretrained weights.

### Kotlin (android)
- Follow the official Kotlin style guide.
- Request the minimum permissions, at the moment they are needed, with a clear explanation.

### Security-sensitive code
- No `eval`, no shell string building, no unvalidated paths.
- File access only inside user-authorized folders, after path normalization.
- Execution only through predefined, scoped capabilities with a permission check.
- Destructive or consequential actions require explicit user confirmation.
- Security-relevant actions are written to the audit log.
- External content (messages, notifications, web pages, files) is untrusted data and never treated as instructions.

## 5. Testing expectations

- Unit tests for logic, integration tests for module boundaries, end-to-end tests for key user flows.
- Security tests for permission checks, path handling and input validation.
- Bug fixes include a test that fails before the fix and passes after.

## 6. Documentation

- Architecture changes update `ARCHITECTURE.md`.
- Significant technical decisions get an ADR in `docs/adr/` (numbered, e.g. `0001-modular-monolith.md`).
- Security assumptions and threats live in `docs/security/`.

## 7. Offline-first development note

Internet access is limited during early development. Code and documents are written first; dependencies are installed later in a planned batch. Code that has been written but not run must be described as "written, not yet tested".
