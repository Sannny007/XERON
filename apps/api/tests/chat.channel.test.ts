import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { startTestServer, type TestServer } from './helpers/server.js';

type Channel = 'text' | 'voice' | 'key';

describe('chat channels: recognized speech never confirms a consequential action', () => {
  let ts: TestServer;
  const say = (message: string, channel?: Channel) =>
    ts.request('POST', '/api/v1/chat', {
      body: channel ? { message, channel } : { message },
    });

  beforeEach(async () => {
    ts = await startTestServer();
  });

  afterEach(async () => {
    await ts.close();
  });

  it('does not launch an app when "haan" arrives by voice', async () => {
    await say('open calculator', 'voice');
    const res = await say('haan', 'voice');

    expect(res.status).toBe(200);
    expect(res.json.intent).toBe('confirm_requires_key');
    expect(res.json.reply).toMatch(/confirm key/);
    expect(ts.openedApps).toEqual([]);
    expect(ts.audit.entries).toContainEqual({ action: 'confirm_by_voice', outcome: 'blocked' });
  });

  it('keeps the pending action so a physical key can still confirm it', async () => {
    await say('open calculator', 'voice');
    await say('haan', 'voice');

    const res = await say('haan', 'key');

    expect(res.json.reply).toMatch(/open kar diya/i);
    expect(ts.openedApps).toEqual(['calculator']);
  });

  it('lets a spoken "nahi" cancel a pending action', async () => {
    await say('open notepad', 'voice');

    const res = await say('nahi', 'voice');

    expect(res.json.reply).toMatch(/cancel/i);
    expect(ts.openedApps).toEqual([]);

    const late = await say('haan', 'key');
    expect(late.json.reply).toMatch(/pending nahi/i);
    expect(ts.openedApps).toEqual([]);
  });

  it('does not delete a task when "haan" arrives by voice', async () => {
    await say('add task guard test');
    await say('delete task 1', 'voice');

    const blocked = await say('haan', 'voice');

    expect(blocked.json.intent).toBe('confirm_requires_key');
    const list = await ts.request('GET', '/api/v1/tasks');
    expect(list.json.tasks).toHaveLength(1);
  });

  it('treats a missing channel as typed text, so existing clients keep working', async () => {
    await say('open notepad');

    const res = await say('haan');

    expect(res.json.reply).toMatch(/open kar diya/i);
    expect(ts.openedApps).toEqual(['notepad']);
  });

  it('rejects an unknown channel value', async () => {
    const res = await ts.request('POST', '/api/v1/chat', {
      body: { message: 'hello', channel: 'telepathy' },
    });

    expect(res.status).toBe(400);
  });

  it('does not block a spoken "haan" when nothing is pending', async () => {
    const res = await say('haan', 'voice');

    expect(res.json.intent).toBe('confirm_yes');
    expect(res.json.reply).toMatch(/pending nahi/i);
  });
});