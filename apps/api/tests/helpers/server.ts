import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { createApp } from '../../src/app.js';
import { loadConfig } from '../../src/config.js';
import { MemoryAuditLog } from '../../src/modules/audit/audit.js';
import { InMemoryTaskRepository } from '../../src/modules/tasks/task.repository.js';
import type { VoiceTranscriber } from '../../src/modules/voice/voice.routes.js';
import type { WindowsAppId, WindowsActions } from '../../src/modules/windows/windows.actions.js';
import type { WindowsFileActions } from '../../src/modules/windows/windows.files.js';
import { InMemoryMemoryRepository, type MemoryRepository } from '../../src/modules/memory/memory.repository.js';
import {
  InMemoryChatSessionRepository,
  type ChatSessionRepository,
} from '../../src/modules/chat/session.repository.js';

export interface RequestOptions {
  headers?: http.OutgoingHttpHeaders;
  body?: unknown;
  raw?: string | Buffer;
}

export interface TestServerOptions {
  transcribe?: VoiceTranscriber['transcribe'];
  speak?: VoiceTranscriber['speak'];
  stopSpeaking?: VoiceTranscriber['stopSpeaking'];
  windowsFileActions?: WindowsFileActions;
  memories?: MemoryRepository;
  chatSessions?: ChatSessionRepository;
}

export interface ApiResponse {
  status: number;
  headers: http.IncomingHttpHeaders;
  text: string;
  json: any;
}

export interface TestServer {
  tasks: InMemoryTaskRepository;
  audit: MemoryAuditLog;
  voice: VoiceTranscriber;
  openedApps: WindowsAppId[];
  memories: MemoryRepository;
  chatSessions: ChatSessionRepository;
  request(method: string, path: string, options?: RequestOptions): Promise<ApiResponse>;
  close(): Promise<void>;
}

export async function startTestServer(
  options: TestServerOptions = {},
): Promise<TestServer> {
  const tasks = new InMemoryTaskRepository();
  const audit = new MemoryAuditLog();
  const openedApps: WindowsAppId[] = [];
  const voice: VoiceTranscriber = {
    transcribe: options.transcribe ?? (async () => 'test transcript'),
    speak: options.speak ?? (async () => {}),
    stopSpeaking: options.stopSpeaking ?? (async () => {}),
  };
  const windows: WindowsActions = {
    openApp: async (app) => {
      openedApps.push(app);
    },
  };
  const windowsFiles: WindowsFileActions = options.windowsFileActions ?? {
    createFile: async () => {},
    createFolder: async () => {},
    deleteFile: async () => {},
    deleteFolder: async () => {},
  };
  const memories = options.memories ?? new InMemoryMemoryRepository();
  const chatSessions = options.chatSessions ?? new InMemoryChatSessionRepository();
  const app = createApp(
    loadConfig({ NODE_ENV: 'test', XERON_API_PORT: '0' }),
    { tasks, audit, voice, windows, windowsFiles, memories, chatSessions },
  );

  const server = await new Promise<http.Server>((resolve) => {
    const s = app.listen(0, '127.0.0.1', () => resolve(s));
  });
  const port = (server.address() as AddressInfo).port;

  const request = (method: string, path: string, options: RequestOptions = {}) =>
    new Promise<ApiResponse>((resolve, reject) => {
      const payload =
        options.raw ?? (options.body !== undefined ? JSON.stringify(options.body) : undefined);
      const headers: http.OutgoingHttpHeaders = { host: `127.0.0.1:${port}`, ...options.headers };
      if (payload !== undefined) {
        if (headers['content-type'] === undefined) headers['content-type'] = 'application/json';
        headers['content-length'] = Buffer.isBuffer(payload)
          ? payload.length
          : Buffer.byteLength(payload);
      }
      const req = http.request({ host: '127.0.0.1', port, path, method, headers }, (res) => {
        let text = '';
        res.on('data', (chunk) => (text += chunk));
        res.on('end', () => {
          let json: any = null;
          try {
            json = text ? JSON.parse(text) : null;
          } catch {
            json = null;
          }
          resolve({ status: res.statusCode ?? 0, headers: res.headers, text, json });
        });
      });
      req.on('error', reject);
      if (payload !== undefined) req.write(payload);
      req.end();
    });

  return {
    tasks,
    audit,
    voice,
    openedApps,
    memories,
    chatSessions,
    request,
    close: () => new Promise<void>((resolve) => server.close(() => resolve())),
  };
}