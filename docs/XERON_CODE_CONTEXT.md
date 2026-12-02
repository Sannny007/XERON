# XERON Code Context

Generated from the current working tree. Original source files were not modified.


---

## File: apps/api/package.json

```text
{
  "name": "@xeron/api",
  "version": "0.0.0",
  "private": true,
  "type": "module",
  "dependencies": {
    "@xeron/contracts": "*",
    "express": "^5.3.0",
    "zod": "^4.6.7"
  },
  "scripts": {
    "dev": "tsx watch src/server.ts",
    "start": "tsx src/server.ts",
    "test": "vitest run",
    "typecheck": "tsc --noEmit"
  }
}

``


---

## File: packages/contracts/package.json

```text
{
  "name": "@xeron/contracts",
  "version": "0.0.0",
  "private": true,
  "type": "module",
  "exports": {
    ".": {
      "types": "./src/index.ts",
      "default": "./src/index.ts"
    }
  },
  "scripts": {
    "typecheck": "tsc --noEmit"
  },
  "dependencies": {
    "zod": "^4.6.7"
  }
}

``


---

## File: apps/api/src/app.ts

```text
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import express, { type NextFunction, type Request, type Response } from 'express';
import type { AppConfig } from './config.js';
import { AppError, toErrorBody } from './errors.js';
import type { AuditLog } from './modules/audit/audit.js';
import { createChatRouter } from './modules/chat/chat.routes.js';
import { ChatService } from './modules/chat/chat.service.js';
import type { TaskRepository } from './modules/tasks/task.repository.js';
import { createTaskRouter } from './modules/tasks/task.routes.js';

export interface AppDependencies {
  tasks: TaskRepository;
  audit: AuditLog;
}

const ALLOWED_HOSTNAMES = new Set(['127.0.0.1', 'localhost', '[::1]']);


const DASHBOARD_PREVIEW = fileURLToPath(new URL('../../web/preview/index.html', import.meta.url));
const DASHBOARD_CSP =
  "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";


function hostGuard(req: Request, _res: Response, next: NextFunction): void {
  const hostname = (req.headers.host ?? '').replace(/:\d+$/, '').toLowerCase();
  if (!ALLOWED_HOSTNAMES.has(hostname)) {
    next(new AppError(403, 'HOST_NOT_ALLOWED', 'Host header is not allowed.'));
    return;
  }
  next();
}


function originGuard(req: Request, _res: Response, next: NextFunction): void {
  const origin = req.headers.origin;
  if (origin === undefined || req.method === 'GET' || req.method === 'HEAD') {
    next();
    return;
  }
  let hostname = '';
  try {
    hostname = new URL(origin).hostname.toLowerCase();
  } catch {
    hostname = '';
  }
  if (!ALLOWED_HOSTNAMES.has(hostname)) {
    next(new AppError(403, 'ORIGIN_NOT_ALLOWED', 'Origin is not allowed.'));
    return;
  }
  next();
}

function requireJson(req: Request, _res: Response, next: NextFunction): void {
  const writes = req.method === 'POST' || req.method === 'PATCH' || req.method === 'PUT';
  if (writes && !req.is('application/json')) {
    next(new AppError(415, 'UNSUPPORTED_MEDIA_TYPE', 'Content-Type must be application/json.'));
    return;
  }
  next();
}

function securityHeaders(_req: Request, res: Response, next: NextFunction): void {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'");
  res.setHeader('Referrer-Policy', 'no-referrer');
  next();
}

export function createApp(config: AppConfig, deps: AppDependencies): express.Express {
  const app = express();
  app.disable('x-powered-by');

  app.use(hostGuard);
  app.use(securityHeaders);
  app.use(originGuard);
  app.use(requireJson);
  
  app.use(express.json({ limit: '100kb' }));

  if (config.env !== 'production') {
    app.get('/', (_req: Request, res: Response, next: NextFunction) => {
      try {
        const html = readFileSync(DASHBOARD_PREVIEW, 'utf8');
        res.setHeader('Content-Security-Policy', DASHBOARD_CSP);
        res.type('html').send(html);
      } catch {
        next(new AppError(500, 'DASHBOARD_MISSING', 'Dashboard preview file was not found.'));
      }
    });
  }

  app.get('/api/v1/health', (_req: Request, res: Response) => {
    res.json({
      status: 'ok',
      service: 'xeron-api',
      apiVersion: 'v1',
      env: config.env,
      time: new Date().toISOString(),
    });
  });

  const chat = new ChatService({ tasks: deps.tasks, audit: deps.audit });
  app.use('/api/v1/tasks', createTaskRouter(deps.tasks, deps.audit));
  app.use('/api/v1/chat', createChatRouter(chat));

  app.use((_req: Request, _res: Response, next: NextFunction) => {
    next(new AppError(404, 'NOT_FOUND', 'Route not found.'));
  });


  app.use((err: unknown, _req: Request, res: Response, _next: NextFunction) => {
    if (err instanceof AppError) {
      res.status(err.status).json(toErrorBody(err.code, err.message));
      return;
    }
    const status =
      typeof err === 'object' && err !== null && 'status' in err
        ? Number((err as { status: unknown }).status)
        : 500;
    if (status === 413) {
      res.status(413).json(toErrorBody('PAYLOAD_TOO_LARGE', 'Request body is too large.'));
      return;
    }
    if (status >= 400 && status < 500) {
      res.status(400).json(toErrorBody('BAD_REQUEST', 'Request could not be processed.'));
      return;
    }
    console.error(JSON.stringify({ level: 'error', msg: 'unhandled error', err: String(err) }));
    res.status(500).json(toErrorBody('INTERNAL_ERROR', 'Something went wrong.'));
  });

  return app;
}
``


---

## File: apps/api/src/server.ts

```text
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp } from './app.js';
import { loadConfig } from './config.js';
import { openDatabase } from './db/connection.js';
import { runMigrations } from './db/migrate.js';
import { FileAuditLog } from './modules/audit/audit.js';
import { SqliteTaskRepository } from './modules/tasks/task.sqlite.repository.js';

const config = loadConfig();

// <repo>/data is git-ignored: the database and the audit log live there.
const dataDir = fileURLToPath(new URL('../../../data', import.meta.url));
mkdirSync(dataDir, { recursive: true });

const db = openDatabase(path.join(dataDir, 'xeron.db'));
const applied = runMigrations(db);

const app = createApp(config, {
  tasks: new SqliteTaskRepository(db),
  audit: new FileAuditLog(path.join(dataDir, 'audit.log')),
});

const server = app.listen(config.port, config.host, () => {
  console.log(
    JSON.stringify({
      level: 'info',
      msg: 'xeron-api listening',
      host: config.host,
      port: config.port,
      migrationsApplied: applied,
    }),
  );
});

function shutdown(signal: string): void {
  console.log(JSON.stringify({ level: 'info', msg: 'shutting down', signal }));
  server.close(() => {
    db.close();
    process.exit(0);
  });
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
``


---

## File: apps/api/src/config.ts

```text
import { z } from 'zod';

const envSchema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  // Loopback only: the local API must never listen on the network by accident.
  XERON_API_HOST: z.literal('127.0.0.1').default('127.0.0.1'),
  XERON_API_PORT: z.coerce.number().int().min(0).max(65535).default(4800),
});

export interface AppConfig {
  env: 'development' | 'test' | 'production';
  host: '127.0.0.1';
  port: number;
}

export function loadConfig(source: NodeJS.ProcessEnv = process.env): AppConfig {
  const parsed = envSchema.safeParse(source);
  if (!parsed.success) {
    const details = parsed.error.issues
      .map((issue) => `${issue.path.join('.')}: ${issue.message}`)
      .join('; ');
    throw new Error(`Invalid configuration: ${details}`);
  }
  return {
    env: parsed.data.NODE_ENV,
    host: parsed.data.XERON_API_HOST,
    port: parsed.data.XERON_API_PORT,
  };
}

``


---

## File: apps/api/src/errors.ts

```text
export class AppError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'AppError';
  }
}

export interface ErrorBody {
  error: {
    code: string;
    message: string;
  };
}

export function toErrorBody(code: string, message: string): ErrorBody {
  return { error: { code, message } };
}
``


---

## File: apps/api/src/modules/audit/audit.ts

```text
import { appendFileSync, mkdirSync } from "node:fs";
import path from "node:path";

export interface AuditLog {
  record(action: string, outcome: string): void;
}

export class FileAuditLog implements AuditLog {
  constructor(private readonly file: string) {}

  record(action: string, outcome: string): void {
    try {
      mkdirSync(path.dirname(this.file), { recursive: true });
      appendFileSync(
        this.file,
        JSON.stringify({ time: new Date().toISOString(), action, outcome }) + '\n',
      );
    } catch {
      // Logging must never crash the server.
    }
  }
}

// Used in tests

export class MemoryAuditLog implements AuditLog {
  readonly entries: Array<{ action: string; outcome: string }> = [];

  record(action: string, outcome: string): void {
    this.entries.push({ action, outcome });
  }
}
``


---

## File: apps/api/src/modules/brain/interpret.ts

```text
export const MAX_MESSAGE_LENGTH = 300;

export type Intent =
  | { type: 'greet' }
  | { type: 'thanks' }
  | { type: 'who' }
  | { type: 'help' }
  | { type: 'time' }
  | { type: 'date' }
  | { type: 'system_status' }
  | { type: 'list_tasks' }
  | { type: 'add_task'; title: string }
  | { type: 'complete_task'; number: number }
  | { type: 'delete_task'; number: number }
  | { type: 'confirm_yes' }
  | { type: 'confirm_no' }
  | { type: 'too_long' }
  | { type: 'unknown' };

const YES = /^(?:haan|han|ha|yes|y|ok|okay|confirm|kar do)[.! ]*$/i;
const NO = /^(?:nahi|nahin|na|no|n|cancel|ruko|mat karo)[.! ]*$/i;

const ADD_PATTERNS: RegExp[] = [
  /^(?:add|jodo|naya|new)\s+(?:a\s+)?(?:task|kaam)\b\s*(?:karo|kar do)?\s*[:\-]?\s*(.*)$/i,
  /^(?:task|kaam)\s+(?:add|jodo|banao)\b\s*(?:karo|kar do)?\s*[:\-]?\s*(.*)$/i,
];

const COMPLETE_PATTERNS: RegExp[] = [
  /^(?:complete|done|finish|khatam)\s+(?:task\s+)?#?(\d{1,4})$/i,
  /^task\s+#?(\d{1,4})\s+(?:done|complete|ho gaya|khatam)$/i,
];

const DELETE_PATTERNS: RegExp[] = [
  /^(?:delete|remove|hatao|mitao)\s+(?:task\s+)?#?(\d{1,4})$/i,
  /^task\s+#?(\d{1,4})\s+(?:delete|remove|hatao|mitao)$/i,
];

function firstMatch(patterns: RegExp[], text: string): RegExpExecArray | null {
  for (const pattern of patterns) {
    const match = pattern.exec(text);
    if (match) return match;
  }
  return null;
}

export function interpret(input: string): Intent {
  const text = input.trim().replace(/\s+/g, ' ');
  if (text.length === 0) return { type: 'unknown' };
  if (text.length > MAX_MESSAGE_LENGTH) return { type: 'too_long' };

  if (YES.test(text)) return { type: 'confirm_yes' };
  if (NO.test(text)) return { type: 'confirm_no' };

  const add = firstMatch(ADD_PATTERNS, text);
  if (add) return { type: 'add_task', title: (add[1] ?? '').trim() };

  const complete = firstMatch(COMPLETE_PATTERNS, text);
  if (complete) return { type: 'complete_task', number: Number.parseInt(complete[1] ?? '0', 10) };

  const del = firstMatch(DELETE_PATTERNS, text);
  if (del) return { type: 'delete_task', number: Number.parseInt(del[1] ?? '0', 10) };

  if (/\b(?:tum kaun|aap kaun|who are you|apna naam|tumhara naam|naam kya)\b/i.test(text)) {
    return { type: 'who' };
  }
  if (/\b(?:help|madad|commands|kya kar sakte|kya kar sakta)\b/i.test(text)) {
    return { type: 'help' };
  }

  const mentionsTask = /\b(?:tasks?|kaam)\b/i.test(text);
  const asksList = /\b(?:dikhao|batao|list|show|pending|kya|konsa|kaun se|my|mere)\b/i.test(text);
  if (mentionsTask && (asksList || /^(?:tasks?|kaam)$/i.test(text))) {
    return { type: 'list_tasks' };
  }

  if (/\b(?:time|samay|baje|waqt)\b/i.test(text)) return { type: 'time' };
  if (/\b(?:date|tarikh|tareekh|din)\b/i.test(text)) return { type: 'date' };
  if (/\b(?:ram|memory|status|system|cpu|laptop)\b/i.test(text)) return { type: 'system_status' };
  if (/\b(?:thanks|thank you|thx|shukriya|dhanyavad)\b/i.test(text)) return { type: 'thanks' };

  if (
    /^(?:hi|hello|hey|namaste|namaskar|salaam|good (?:morning|afternoon|evening))(?:\s+xeron)?[.! ]*$/i.test(text) ||
    /^xeron[.! ]*$/i.test(text)
  ) {
    return { type: 'greet' };
  }

  return { type: 'unknown' };
}
``


---

## File: apps/api/src/modules/chat/chat.routes.ts

```text
import express, { type NextFunction, type Request, type Response } from 'express';
import { ChatRequestSchema } from '@xeron/contracts';
import { AppError } from '../../errors.js';
import type { ChatService } from './chat.service.js';

export function createChatRouter(chat: ChatService): express.Router {
  const router = express.Router();

  router.post('/', (req: Request, res: Response, next: NextFunction) => {
    const parsed = ChatRequestSchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send exactly { "message": "text" } (1 to 1000 characters).'));
      return;
    }
    res.json(chat.handle(parsed.data.message));
  });

  return router;
}
``


---

## File: apps/api/src/modules/chat/chat.service.ts

```text
import os from 'node:os';
import type { ChatResponse } from '@xeron/contracts';
import type { AuditLog } from '../audit/audit.js';
import { interpret, type Intent } from '../brain/interpret.js';
import type { TaskRepository } from '../tasks/task.repository.js';

const PENDING_TTL_MS = 30_000;
const TITLE_MAX = 120;

interface PendingDelete {
  taskId: string;
  title: string;
  expiresAt: number;
}

interface Result {
  reply: string;
  refresh?: boolean;
}

export interface ChatServiceDeps {
  tasks: TaskRepository;
  audit: AuditLog;
  now?: () => Date;
}

function assertNever(value: never): never {
  throw new Error(`Unhandled intent: ${JSON.stringify(value)}`);
}

export class ChatService {
  
  private pending: PendingDelete | null = null;
  private readonly now: () => Date;

  constructor(private readonly deps: ChatServiceDeps) {
    this.now = deps.now ?? (() => new Date());
  }

  handle(message: string): ChatResponse {
    const intent = interpret(message);
    const isConfirmation = intent.type === 'confirm_yes' || intent.type === 'confirm_no';

    
    if (this.pending && this.now().getTime() > this.pending.expiresAt) this.pending = null;
    const cancelled = this.pending !== null && !isConfirmation;
    if (cancelled) this.pending = null;

    const result = this.run(intent);
    const prefix = cancelled ? '(Pichla pending action cancel kar diya.)\n' : '';
    return { reply: prefix + result.reply, intent: intent.type, refresh: result.refresh ?? false };
  }

  private greeting(): string {
    const hour = this.now().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  }

  private run(intent: Intent): Result {
    const { tasks, audit } = this.deps;

    switch (intent.type) {
      case 'greet':
        return {
          reply: `${this.greeting()} Sir! Main XERON hoon. 'help' likhiye, to batata hoon ki main abhi kya kar sakta hoon.`,
        };

      case 'thanks':
        return { reply: 'Koi baat nahi, Sir.' };

      case 'who':
        return {
          reply:
            'Main XERON hoon, aapka personal AI companion project. Abhi main ek rule-based (deterministic) brain par chal raha hoon. Custom neural model abhi Planned hai, aur main uska dikhawa nahi karunga.',
        };

      case 'help':
        return {
          reply: [
            'Sir, abhi main ye kar sakta hoon:',
            '- time batao / date batao',
            '- system status (laptop ki RAM)',
            '- tasks dikhao',
            '- add task <naam>   (jaise: add task dudh lana)',
            '- complete task <number>',
            '- delete task <number>   (pehle aapse confirm karunga)',
            'Baaki sab abhi Planned hai.',
          ].join('\n'),
        };

      case 'time':
        return {
          reply: `Sir, abhi ${this.now().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })} baj rahe hain.`,
        };

      case 'date':
        return {
          reply: `Sir, aaj ${this.now().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} hai.`,
        };

      case 'system_status': {
        const totalMB = Math.round(os.totalmem() / 1048576);
        const usedMB = totalMB - Math.round(os.freemem() / 1048576);
        const pct = Math.round((usedMB / totalMB) * 100);
        return {
          reply: `Sir, laptop ki RAM ${usedMB}/${totalMB} MB (${pct}%) use ho rahi hai. CPU threads: ${os.cpus().length}.`,
        };
      }

      case 'list_tasks': {
        const list = tasks.list();
        if (list.length === 0) return { reply: 'Sir, abhi koi task nahi hai.' };
        const lines = list.map((t, i) => `${i + 1}. ${t.done ? '[done]' : '[ ]'} ${t.title}`);
        return { reply: `Sir, aapke tasks:\n${lines.join('\n')}` };
      }

      case 'add_task': {
        const title = intent.title.trim();
        if (title.length < 1 || title.length > TITLE_MAX) {
          return { reply: 'Sir, task ka naam 1 se 120 characters ka hona chahiye. Jaise: add task dudh lana' };
        }
        const task = tasks.create(title);
        audit.record('add_task', 'ok');
        return {
          reply: `Theek hai Sir, task add kar diya: "${task.title}" (#${tasks.list().length})`,
          refresh: true,
        };
      }

      case 'complete_task': {
        const task = tasks.list()[intent.number - 1];
        if (!task) return { reply: `Sir, task #${intent.number} nahi mila. 'tasks dikhao' se list dekh lijiye.` };
        if (task.done) return { reply: `Sir, task #${intent.number} pehle se done hai.` };
        tasks.update(task.id, { done: true });
        audit.record('complete_task', 'ok');
        return { reply: `Shabash Sir! Task #${intent.number} done: "${task.title}"`, refresh: true };
      }

      
      case 'delete_task': {
        const task = tasks.list()[intent.number - 1];
        if (!task) return { reply: `Sir, task #${intent.number} nahi mila.` };
        this.pending = {
          taskId: task.id,
          title: task.title,
          expiresAt: this.now().getTime() + PENDING_TTL_MS,
        };
        return {
          reply: `Sir, task #${intent.number} "${task.title}" delete karna hai? Ye wapas nahi aayega. 'haan' ya 'nahi' likhiye (30 second mein).`,
        };
      }

      case 'confirm_yes': {
        const action = this.pending;
        if (!action) return { reply: 'Sir, abhi confirm karne ke liye kuch pending nahi hai.' };
        this.pending = null;
        const removed = tasks.remove(action.taskId);
        audit.record('delete_task', removed ? 'ok' : 'not_found');
        return {
          reply: removed ? `Delete kar diya: "${action.title}".` : 'Sir, wo task pehle hi hata hua tha.',
          refresh: true,
        };
      }

      case 'confirm_no': {
        const had = this.pending !== null;
        this.pending = null;
        return { reply: had ? 'Theek hai Sir, cancel kar diya.' : 'Sir, kuch pending nahi tha.' };
      }

      case 'too_long':
        return { reply: 'Sir, message thoda bada hai. Chhota karke bhejiye (300 characters tak).' };

      case 'unknown':
        return {
          reply:
            "Sir, ye mujhe abhi samajh nahi aaya. Main abhi rule-based hoon, neural model Planned hai. 'help' likhiye.",
        };

      default:
        return assertNever(intent);
    }
  }
}
``


---

## File: apps/api/src/modules/tasks/task.repository.ts

```text
import { randomUUID } from 'node:crypto';
import type { Task } from '@xeron/contracts';

export interface TaskPatch {
  title?: string | undefined;
  done?: boolean | undefined;
}

export interface TaskRepository {
  list(): Task[];
  get(id: string): Task | undefined;
  create(title: string): Task;
  update(id: string, patch: TaskPatch): Task | undefined;
  remove(id: string): boolean;
}

export class InMemoryTaskRepository implements TaskRepository {
  private readonly tasks = new Map<string, Task>();

  list(): Task[] {
    return [...this.tasks.values()].map((task) => ({ ...task }));
  }

  get(id: string): Task | undefined {
    const task = this.tasks.get(id);
    return task ? { ...task } : undefined;
  }

  create(title: string): Task {
    const now = new Date().toISOString();
    const task: Task = {
      id: randomUUID(),
      title,
      done: false,
      createdAt: now,
      updatedAt: now,
    };
    this.tasks.set(task.id, task);
    return { ...task };
  }

    update(id: string, patch: TaskPatch): Task | undefined {
    const existing = this.tasks.get(id);
    if(!existing) return undefined;
    const updated: Task = {
      ...existing,
      title: patch.title ?? existing.title,
      done: patch.done ?? existing.done,
      updatedAt: new Date().toISOString(),
    };
    this.tasks.set(id, updated);
    return { ...updated };
  }

  remove(id: string): boolean {
    return this.tasks.delete(id);
  }
}
``


---

## File: apps/api/src/modules/tasks/task.routes.ts

```text
import express, { type NextFunction, type Request, type Response } from 'express';
import { z } from 'zod';
import { CreateTaskSchema, UpdateTaskSchema } from '@xeron/contracts';
import { AppError } from '../../errors.js';
import type { AuditLog } from '../audit/audit.js';
import type { TaskRepository } from './task.repository.js';

// A task id from the URL is untrusted input: validate it before using it.
const IdSchema = z.uuid();

export function createTaskRouter(tasks: TaskRepository, audit: AuditLog): express.Router {
  const router = express.Router();

  router.get('/', (_req: Request, res: Response) => {
    res.json({ tasks: tasks.list() });
  });

  router.post('/', (req: Request, res: Response, next: NextFunction) => {
    const parsed = CreateTaskSchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send exactly { "title": "1 to 120 characters" }.'));
      return;
    }
    const task = tasks.create(parsed.data.title);
    audit.record('add_task', 'ok');
    res.status(201).json(task);
  });

  router.patch('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Task id is not valid.'));
      return;
    }
    const parsed = UpdateTaskSchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send { "title"?: string, "done"?: boolean } (at least one).'));
      return;
    }
    const updated = tasks.update(id.data, parsed.data);
    if (!updated) {
      next(new AppError(404, 'NOT_FOUND', 'Task not found.'));
      return;
    }
    audit.record('update_task', 'ok');
    res.json(updated);
  });

  router.delete('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Task id is not valid.'));
      return;
    }
    if (!tasks.remove(id.data)) {
      next(new AppError(404, 'NOT_FOUND', 'Task not found.'));
      return;
    }
    audit.record('delete_task', 'ok');
    res.status(204).end();
  });

  return router;
}
``


---

## File: apps/api/src/modules/tasks/task.sql.repository.ts

```text
import { randomUUID } from "node:crypto";
import type { Task } from "@xeron/contracts";
import type { SqliteDatabase } from "../../db/connection.js";
import type { TaskPatch, TaskRepository } from "./task.repository.js";

interface TaskRow {
  id: string;
  title: string;
  done: number;
  created_at: string;
  updated_at: string;
}

const COLUMNS = 'id, title, done, created_at, updated_at';

function toTask(row: TaskRow): Task {
  return {
    id: row.id,
    title: row.title,
    done: row.done === 1,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

export class SqliteTaskRepository implements TaskRepository {
  constructor(private readonly db: SqliteDatabase) {}

  list(): Task[] {
    const rows = this.db
    .prepare(`SELECT ${COLUMNS} FROM tasks ORDER BY created_at ASC, rowid ASC`)
    .all() as TaskRow[];
    return rows.map(toTask);
  }

  get(id: string): Task | undefined {
    const row = this.db.prepare(`SELECT ${COLUMNS} FROM tasks WHERE id = ?`).get(id) as
    | TaskRow
    | undefined;
  return row ? toTask(row) : undefined;
  }

  create(title: string): Task {
    const now = new Date().toISOString();
    const id = randomUUID();
    this.db
      .prepare('INSERT INTO tasks (id, title, done, created_at, updated_at) VALUES (?, ?, 0, ?, ?)').run(id, title, now, now);
    return { id, title, done: false, createdAt: now, updatedAt: now };
  }

  update(id: string, patch: TaskPatch): Task | undefined {
    const existing = this.get(id);
    if (!existing) return undefined;

    const title = patch.title ?? existing.title;
    const done = patch.done ?? existing.done;
    const updatedAt = new Date().toISOString();

    this.db
      .prepare('UPDATE tasks SET title = ?, done = ?, updated_at = ? WHERE id = ?')
      .run(title, done ? 1 : 0, updatedAt, id);


      return { ...existing, title, done, updatedAt };
  }

  remove(id: string): boolean {
    const result = this.db.prepare('DELETE FROM tasks WHERE id = ?').run(id);
    return Number(result.changes) > 0;
  }
}
``


---

## File: packages/contracts/src/index.ts

```text
export * from './task.js';
export * from './chat.js';
``


---

## File: packages/contracts/src/chat.ts

```text
import { z } from "zod";

export const ChatRequestSchema = z.object({ message: z.string().trim().min(1).max(1000) }).strict();

export type ChatRequest = z.infer<typeof ChatRequestSchema>;

export interface ChatResponse {
  reply: string;
  intent: string;
  refresh: boolean;
}
``


---

## File: packages/contracts/src/task.ts

```text
import { z } from 'zod';

const titleSchema = z.string().trim().min(1).max(120);

export const TaskSchema = z.object({
  id: z.string().uuid(),
  title: titleSchema,
  done: z.boolean(),
  createdAt: z.string().datetime(),
  updatedAt: z.string().datetime(),
});

export const CreateTaskSchema = z.object({ title: titleSchema }).strict();

export const UpdateTaskSchema = z.object({
  title: titleSchema.optional(),
  done: z.boolean().optional(),
})
.strict()
.refine((value) => value.title !== undefined || value.done !== undefined, {
  message: 'At least one field must be provided.',
});

export type Task = z.infer<typeof TaskSchema>;
export type CreateTaskInput = z.infer<typeof CreateTaskSchema>;
export type UpdateTaskInput = z.infer<typeof UpdateTaskSchema>;
``

