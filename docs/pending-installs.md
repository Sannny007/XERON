# Pending installs (not installed yet)

Nothing below is installed. Install in one batch when internet is reliable (Bhopal).
Add every new dependency here with a reason before using it (see CONTRIBUTING.md).

## apps/api

| Package | Type | Why it is needed |
|---|---|---|
| express | runtime | HTTP server and routing for the local API |
| zod | runtime | Input and configuration validation at every boundary |

| zod (for @xeron/contracts) | runtime | Shared validation schemas |

| typescript | dev | Strict type checking |
| tsx | dev | Run TypeScript directly in development |
| vitest | dev | Test runner |
| @types/node | dev | Node.js type definitions |
| @types/express | dev | Express type definitions |
| zod (for @xeron/contracts) | runtime | Shared validation schemas |

## Checks to run after install

- Confirm Express major version and that the code in apps/api/src runs on Node 26.
- Run: npm run typecheck, npm test