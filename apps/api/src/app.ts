import express, { type NextFunction, type Request, type Response } from 'express';
import type { AppConfig } from './config.js';
import { AppError, toErrorBody } from './errors.js';
import type { AuditLog } from './modules/audit/audit.js';
import { createChatRouter } from './modules/chat/chat.routes.js';
import { ChatService } from './modules/chat/chat.service.js';
import { createVoiceRouter, type VoiceTranscriber } from './modules/voice/voice.routes.js';
import type { TaskRepository } from './modules/tasks/task.repository.js';
import { createTaskRouter } from './modules/tasks/task.routes.js';
import type { WindowsActions } from './modules/windows/windows.actions.js';
import type { WindowsFileActions } from './modules/windows/windows.files.js';
import { createMemoryRouter } from './modules/memory/memory.routes.js';
import type { MemoryRepository } from './modules/memory/memory.repository.js';
import type { ChatSessionRepository } from './modules/chat/session.repository.js';
import { GeminiService } from './modules/chat/gemini.service.js';

export interface AppDependencies {
  tasks: TaskRepository;
  audit: AuditLog;
  voice: VoiceTranscriber;
  windows: WindowsActions;
  windowsFiles: WindowsFileActions;
  memories: MemoryRepository;
  chatSessions: ChatSessionRepository;
}

const ALLOWED_HOSTNAMES = new Set(['127.0.0.1', 'localhost', '[::1]']);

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
  app.use('/api/v1/voice', createVoiceRouter(deps.voice));
  app.use(requireJson);
  
  app.use(express.json({ limit: '100kb' }));

  app.get('/api/v1/health', (_req: Request, res: Response) => {
    res.json({
      status: 'ok',
      service: 'xeron-api',
      apiVersion: 'v1',
      env: config.env,
      time: new Date().toISOString(),
    });
  });

  const chat = new ChatService({
    ...(config.geminiApiKey ? { gemini: new GeminiService(config.geminiApiKey) } : {}),
    tasks: deps.tasks,
    audit: deps.audit,
    windows: deps.windows,
    windowsFiles: deps.windowsFiles,
    memories: deps.memories,
  });
  app.use('/api/v1/tasks', createTaskRouter(deps.tasks, deps.audit));
  app.use('/api/v1/memories', createMemoryRouter(deps.memories, deps.audit));
  app.use('/api/v1/chat', createChatRouter(chat, deps.chatSessions));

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