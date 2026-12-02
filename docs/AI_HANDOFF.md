# XERON AI Handoff

## Project location
`D:\XERON`

## Project state
Existing Git repository. Do not create a new project or overwrite existing code.

## Current architecture
- Root npm workspace
- `apps/api`
- `packages/contracts`
- Express 5 API
- TypeScript
- Zod contracts
- Vitest
- SQLite database and migrations
- Task, Chat, Brain, and Audit modules

## Latest verification
- `npm test`: 60 passed, 1 todo
- `npm run typecheck`: failed with one known error

## Known typecheck issue
`apps/api/src/server.ts` imports:

`./modules/tasks/task.sqlite.repository.js`

But the actual files in `apps/api/src/modules/tasks/` are:
- `task.repository.ts`
- `task.routes.ts`
- `task.sql.repository.ts`

The user has explicitly asked to postpone fixing this issue until after the AI collaboration workflow is established.

## Git status
There are existing modified and untracked files. Preserve them. Do not reset or discard changes.

## Current priority
Set up a free workflow so ChatGPT and Claude can independently continue working on XERON using the same project context and handoff information.

## Next task
1. Create this handoff file in the repository.
2. Add the same project instructions to ChatGPT Project and Claude Project.
3. Upload the handoff file and selected project files to both AI projects.
4. Establish a repeatable handoff process.

## Handoff rule
Before switching AI:
- Ask the current AI to update this file.
- Save its changes in the local repository.
- Upload the updated file to the other AI.
- Tell the other AI to continue from the next task listed here.

The local Git repository is the source of truth for code.