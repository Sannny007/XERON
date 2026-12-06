import { afterEach, describe, expect, it } from 'vitest';
import { startTestServer, type TestServer } from './helpers/server.js';

let server: TestServer;

afterEach(async () => {
  await server?.close();
});

describe('/api/v1/memories', () => {
  it('creates and lists only explicitly submitted memories', async () => {
    server = await startTestServer();

    const created = await server.request('POST', '/api/v1/memories', {
      body: { content: 'I prefer concise explanations.' },
    });
    const listed = await server.request('GET', '/api/v1/memories');

    expect(created.status).toBe(201);
    expect(listed.json.memories).toEqual([created.json]);
    expect(server.audit.entries).toContainEqual({ action: 'create_memory', outcome: 'ok' });
  });

  it('rejects empty or oversized memories', async () => {
    server = await startTestServer();

    const empty = await server.request('POST', '/api/v1/memories', {
      body: { content: '  ' },
    });
    const oversized = await server.request('POST', '/api/v1/memories', {
      body: { content: 'x'.repeat(241) },
    });

    expect(empty.status).toBe(400);
    expect(oversized.status).toBe(400);
    expect(server.memories.list()).toEqual([]);
  });

  it('deletes only the selected memory id', async () => {
    server = await startTestServer();
    const first = await server.request('POST', '/api/v1/memories', {
      body: { content: 'First fact' },
    });
    const second = await server.request('POST', '/api/v1/memories', {
      body: { content: 'Second fact' },
    });

    const deleted = await server.request('DELETE', `/api/v1/memories/${first.json.id}`);

    expect(deleted.status).toBe(204);
    expect(server.memories.list().map((memory) => memory.content)).toEqual(['Second fact']);
    expect((await server.request('DELETE', `/api/v1/memories/${second.json.id}`)).status).toBe(204);
  });
});
