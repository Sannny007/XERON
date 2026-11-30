import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { createApp } from '../src/app.js';
import { loadConfig } from '../src/config.js';

let server: http.Server;
let port = 0;

beforeAll(async () => {
  const app = createApp(loadConfig({ NODE_ENV: 'test', XERON_API_PORT: '0' }));
  await new Promise<void>((resolve) => {
    server = app.listen(0, '127.0.0.1', () => resolve());
  });
  port = (server.address() as AddressInfo).port;
});

afterAll(async () => {
  await new Promise<void>((resolve) => server.close(() => resolve()));
});

function get(path: string, headers: http.OutgoingHttpHeaders = {}) {
  return new Promise<{ status: number; headers: http.IncomingHttpHeaders; body: string }>(
    (resolve, reject) => {
      const req = http.request(
        { host: '127.0.0.1', port, path, method: 'GET', headers },
        (res) => {
          let body = '';
          res.on('data', (chunk) => (body += chunk));
          res.on('end', () => 
            resolve({ status: res.statusCode ?? 0, headers: res.headers, body }),
          );
        },
      );
      req.on('error', reject);
      req.end();
    },
  );
}

describe('GET /api/v1/health', () => {
  it('returns ok', async () => {
    const res = await get('/api/v1/health');
    expect(res.status).toBe(200);
    expect(JSON.parse(res.body).status).toBe('ok');
  });

  it('sets security headers and hides x-powered-by', async () => {
    const res = await get('/api/v1/health');
    expect(res.headers['x-content-type-options']).toBe('nosniff');
    expect(res.headers['cache-control']).toBe('no-store');
    expect(res.headers['x-powered-by']).toBeUndefined();
  });

  it('rejects a non-loopback Host header (DNS rebinding protection)', async () => {
    const res = await get('/api/v1/health', { host: 'evil.example.com' });
    expect(res.status).toBe(403);
    expect(JSON.parse(res.body).error.code).toBe('HOST_NOT_ALLOWED');
  });
});


describe('unknown routes', () => {
  it('returns a structured 404 without internal details', async () => {
    const res = await get('/api/v1/does-not-exists');
    expect(res.status).toBe(404);
    expect(JSON.parse(res.body)).toEqual({
      error: { code: 'NOT_FOUND', message: 'Route not found.' },
    });
  });
});

describe('loadConfig', () => {
  it('rejects a non-loopback host', () => {
    expect(() => loadConfig({ XERON_API_HOST: '0.0.0.0' })).toThrow('Invalid configuration');
  });
});