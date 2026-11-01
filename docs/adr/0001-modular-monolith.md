# ADR-0001: Modular monolith instead of microservices

- Status: Accepted
- Date: 2026-11-01

## Context

XERON runs on an 8 GB RAM laptop and an 8 GB RAM phone, built by a small team. Many separate services would cost RAM and CPU, make debugging harder, and add network failure modes before we have a real need.

## Decision

Build XERON as a modular monolith: clear module boundaries and shared contracts, deployed as few processes as possible. The planned processes are the local API, the Windows agent and the AI engine, because they differ in privilege level and language.

## Consequences

- Lower RAM and CPU use, simpler debugging and deployment.
- Module boundaries must be kept clean in code, because the compiler will not enforce them for us.
- A module can be split into its own service later if a real requirement appears (record that in a new ADR).

## Alternatives considered

- Microservices from the start: rejected, too heavy for the hardware and too complex for the current stage.
- One single process for everything: rejected, the Windows agent needs a separate privilege boundary and the AI engine is written in Python.
