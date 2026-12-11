import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { startTestServer, type TestServer } from './helpers/server.js';

type Channel = 'text' | 'voice' | 'key';

describe('chat channel safety', () => {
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

  it('does not let recognized speech confirm a pending action', async () => {
    await say('open calculator');

    const blocked = await say('haan', 'voice');

    expect(blocked.status).toBe(200);
    expect(blocked.json.intent).toBe('confirm_requires_key');
    expect(ts.openedApps).toEqual([]);
    expect(ts.audit.entries).toContainEqual({
      action: 'confirm_by_voice',
      outcome: 'blocked',
    });
  });

  it('blocks every spoken confirmation phrase, not only haan', async () => {
    await say('open calculator');

    for (const phrase of ['ok', 'kar do', 'हाँ', 'ठीक है', 'confirm']) {
      const res = await say(phrase, 'voice');
      expect(res.json.intent).toBe('confirm_requires_key');
    }

    expect(ts.openedApps).toEqual([]);
  });

  it('keeps the action pending so a typed confirmation still works', async () => {
    await say('open calculator');
    await say('haan', 'voice');

    const confirmed = await say('haan', 'text');

    expect(confirmed.json.reply).toMatch(/open kar diya/i);
    expect(ts.openedApps).toEqual(['calculator']);
  });

  it('accepts a physical key confirmation', async () => {
    await say('open calculator');

    const confirmed = await say('haan', 'key');

    expect(confirmed.json.reply).toMatch(/open kar diya/i);
    expect(ts.openedApps).toEqual(['calculator']);
  });

  it('lets spoken cancellation through', async () => {
    await say('open notepad');

    const cancelled = await say('nahi', 'voice');

    expect(cancelled.json.reply).toMatch(/cancel/i);
    expect(ts.openedApps).toEqual([]);

    await say('haan', 'text');
    expect(ts.openedApps).toEqual([]);
  });

  it('does not block a voice "haan" when nothing is pending', async () => {
    const res = await say('haan', 'voice');

    expect(res.json.intent).not.toBe('confirm_requires_key');
    expect(ts.openedApps).toEqual([]);
  });

  it('rejects an unknown channel value', async () => {
    const res = await ts.request('POST', '/api/v1/chat', {
      body: { message: 'hello', channel: 'shout' },
    });

    expect(res.status).toBe(400);
    expect(res.json.error.code).toBe('VALIDATION_ERROR');
  });
});