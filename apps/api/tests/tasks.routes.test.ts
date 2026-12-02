import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { startTestServer, type TestServer } from "./helpers/server.js";

let ts: TestServer;

beforeEach(async () => {
  ts = await startTestServer();
});

afterEach(async () => {
  await ts.close();
});

describe('tasks API', () => {
  it('starts with an empty list', async () => {
    const res = await ts.request('GET', '/api/v1/tasks');
    expect(res.status).toBe(200);
    expect(res.json).toEqual({ tasks: [] });
  });

  it('creates a task and lists it', async () => {
    const created = await ts.request('POST', '/api/v1/tasks', { body: { title: 'dudh lana' } });
    expect(created.status).toBe(201);
    expect(created.json.done).toBe(false);
    const list = await ts.request('GET', '/api/v1/tasks');
    expect(list.json.tasks.map((t: { title: string }) => t.title)).toEqual(['dudh lana']);
  });

  it('rejects an empty title', async () => {
    const res = await ts.request('POST', '/api/v1/tasks', { body: { title: '' } });
    expect(res.status).toBe(400);
    expect(res.json.error.code).toBe('VALIDATION_ERROR');
  });

  it('rejects unknown fields', async () => {
    const res = await ts.request('POST', '/api/v1/tasks', { body: { title: 'x', isAdmin: true } });
    expect(res.status).toBe(400);
  });

  it('rejects a non-JSON content type', async () => {
    const res = await ts.request('POST', '/api/v1/tasks', {
      headers: { 'content-type': 'text/plain' },
      raw: '{"title":"x"}',
    });
    expect(res.status).toBe(415);
  });

  it('rejects a write from a foreign Origin', async () => {
    const res = await ts.request('POST', '/api/v1/tasks', {
      headers: { origin: 'http://evil.example.com' },
      body: { title: 'x' },
    });
    expect(res.status).toBe(403);
    expect(res.json.error.code).toBe('ORIGIN_NOT_ALLOWED');
  });

  it('marks a task done', async () => {
    const task = ts.tasks.create('a');
    const res = await ts.request('PATCH', `/api/v1/tasks/${task.id}`, { body: { done: true } });
    expect(res.status).toBe(200);
    expect(res.json.done).toBe(true);
  });

  it('rejects an invalid task id', async () => {
    const res = await ts.request('PATCH', '/api/v1/tasks/abc', { body: { done: true } });
    expect(res.status).toBe(400);
  });

  it('returns 404 for an unknown task id', async () => {
    const res = await ts.request('PATCH', '/api/v1/tasks/00000000-0000-4000-8000-000000000000', { body: { done: true }, });
    expect(res.status).toBe(404);
  });


  it('deletes a task once', async () => {
    const task = ts.tasks.create('a');
    expect((await ts.request('DELETE', `/api/v1/tasks/${task.id}`)).status).toBe(204);
    expect((await ts.request('DELETE', `/api/v1/tasks/${task.id}`)).status).toBe(404);
  });

  it('writes to the audit log without message text', async () => {
    await ts.request('POST', '/api/v1/tasks', { body: { title: 'secret title' } });
    expect(ts.audit.entries).toContainEqual({ action: 'add_task', outcome: 'ok' });
    expect(JSON.stringify(ts.audit.entries)).not.toContain('secret title');
  });
});