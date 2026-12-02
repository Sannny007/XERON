import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { createApp } from '../../src/app.js';
import { loadConfig } from '../../src/config.js';
import { MemoryAuditLog } from '../../src/modules/audit/audit.js';
import { InMemoryTaskRepository } from '../../src/modules/tasks/task.repository.js';

export interface RequestOptions {
  headers?: http.OutgoingHttpHeaders;
  body?: unknown;
  raw?: string;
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
  request(method: string, path: string, options?: RequestOptions): Promise<ApiResponse>;
  close(): Promise<void>;
}

export async function startTestServer(): Promise<TestServer> {
  const tasks = new InMemoryTaskRepository();
  const audit = new MemoryAuditLog();
  const app = createApp(loadConfig({ NODE_ENV: 'test', XERON_API_PORT: '0' }), { tasks, audit });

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
        headers['content-length'] = Buffer.byteLength(payload);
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
    request,
    close: () => new Promise<void>((resolve) => server.close(() => resolve())),
  };
}