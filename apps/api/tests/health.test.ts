import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { loadConfig } from '../src/config.js';
import { startTestServer, type TestServer } from './helpers/server.js';

let ts: TestServer;

beforeEach(async () => {
  ts = await startTestServer();
});

afterEach(async () => {
  await ts.close();
});

describe('GET /api/v1/health', () => {
  it('returns ok', async () => {
    const res = await ts.request('GET', '/api/v1/health');
    expect(res.status).toBe(200);
    expect(res.json.status).toBe('ok');
  });

  it('sets security headers and hides x-powered-by', async () => {
    const res = await ts.request('GET', '/api/v1/health');
    expect(res.headers['x-content-type-options']).toBe('nosniff');
    expect(res.headers['cache-control']).toBe('no-store');
    expect(res.headers['x-powered-by']).toBeUndefined();
  });

  it('rejects a non-loopback Host header (DNS rebinding protection)', async () => {
    const res = await ts.request('GET', '/api/v1/health', { headers: { host: 'evil.example.com' } });
    expect(res.status).toBe(403);
    expect(res.json.error.code).toBe('HOST_NOT_ALLOWED');
  });
});

describe('unknown routes', () => {
  it('returns a structured 404 without internal details', async () => {
    const res = await ts.request('GET', '/api/v1/does-not-exist');
    expect(res.status).toBe(404);
    expect(res.json).toEqual({ error: { code: 'NOT_FOUND', message: 'Route not found.' } });
  });
});

describe('loadConfig', () => {
  it('rejects a non-loopback host', () => {
    expect(() => loadConfig({ XERON_API_HOST: '0.0.0.0' })).toThrow('Invalid configuration');
  });
});