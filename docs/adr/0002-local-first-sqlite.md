# ADR-0002: Local-first storage with SQLite, optional PostgreSQL sync

- Status: Accepted
- Date: 2026-11-01

## Context

Each device (Windows and Android) must work independently and offline. Internet access is limited, and the project budget is Rs. 0.

## Decision

Each device stores its own data in a local SQLite database. PostgreSQL is used only for optional shared synchronization. Redis is added only if a real need is proven. Only user-approved data categories are synced, with an offline queue and conflict resolution.

## Consequences

- Every device keeps working with no network or no other device.
- Sync needs conflict handling, versioning and a clear data model (planned for Phase 6).
- Database schema changes need migrations from day one.
- No paid database hosting is required.

## Alternatives considered

- A central server database as the single source of truth: rejected, it breaks offline independence.
- Syncing everything automatically: rejected, it conflicts with the privacy and user-approved memory requirements.
