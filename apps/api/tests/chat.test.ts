import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { MemoryAuditLog } from '../src/modules/audit/audit.js';
import { ChatService } from '../src/modules/chat/chat.service.js';
import { InMemoryTaskRepository } from '../src/modules/tasks/task.repository.js';
import { startTestServer, type TestServer } from './helpers/server.js';

describe('chat API', () => {
  let ts: TestServer;
  const say = (message: string) => ts.request('POST', '/api/v1/chat', { body: { message } });

  beforeEach(async () => {
    ts = await startTestServer();
  });

  afterEach(async () => {
    await ts.close();
  });

  it('greets as XERON', async () => {
    const res = await say('hello');
    expect(res.status).toBe(200);
    expect(res.json.intent).toBe('greet');
    expect(res.json.reply).toMatch(/XERON/);
  });


  it('admits that it is rule-based, not a neural model', async () => {
    const res = await say('tum kaun ho');
    expect(res.json.reply).toMatch(/rule-based/);
  });


  it('adds a task from chat and asks the dashboard to refresh',)
})