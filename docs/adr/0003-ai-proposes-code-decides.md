# ADR-0003: The AI model proposes actions, deterministic code decides

- Status: Accepted
- Date: 2026-11-01

## Context

A language model can be wrong, and it can be manipulated by text inside messages, notifications, web pages or files (prompt injection). XERON can touch files and launch applications, so a wrong or manipulated output could cause real damage.

## Decision

The AI engine only returns a structured proposal. Every proposal goes through: schema validation, a permission layer, user confirmation for consequential actions, then a predefined scoped executor, and finally the audit log. The AI never runs shell commands and is never the final authority for security decisions. External content is treated as untrusted data.

## Consequences

- A manipulated or wrong model cannot perform an action the permission layer does not allow.
- Every new capability needs an explicit definition, validation schema, permission rule and tests.
- Some convenience is traded for safety (for example confirmation prompts).
- Prompt injection risk is reduced, not removed. The remaining risk is recorded in the threat model.

## Alternatives considered

- Letting the model call tools or a shell directly: rejected, too dangerous.
- Blocking dangerous words with a block-list: rejected, easy to bypass. We use allow-lists of capabilities instead.
