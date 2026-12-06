import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { mkdtemp, mkdir, readFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { createWindowsFileActions } from '../src/modules/windows/windows.files.js';
import { startTestServer, type TestServer } from './helpers/server.js';

describe('chat API', () => {
  let ts: TestServer;
  let userFolder: string;
  const say = (message: string) => ts.request('POST', '/api/v1/chat', { body: { message } });

  beforeEach(async () => {
    userFolder = await mkdtemp(path.join(os.tmpdir(), 'xeron-chat-files-'));
    await mkdir(path.join(userFolder, 'Documents'));
    ts = await startTestServer({
      windowsFileActions: createWindowsFileActions({ platform: 'win32', homeDir: userFolder }),
    });
  });

  afterEach(async () => {
    await ts.close();
    await rm(userFolder, { recursive: true, force: true });
  });

  it('greets as XERON', async () => {
    const res = await say('hello');
    expect(res.status).toBe(200);
    expect(res.json.intent).toBe('greet');
    expect(res.json.reply).toMatch(/XERON/);
  });


  it('does not claim a verified answer for unsupported general questions', async () => {
    const res = await say('explain quantum entanglement');
    expect(res.json.reply).toMatch(/verified jawab/);
    expect(res.json.reply).not.toMatch(/rule-based/);
  });

  it('requires confirmation before launching an allowlisted Windows app', async () => {
    const prompt = await say('open calculator');

    expect(prompt.json.reply).toMatch(/open karna hai/i);
    expect(ts.openedApps).toEqual([]);

    const opened = await say('haan');
    expect(opened.status).toBe(200);
    expect(opened.json.reply).toMatch(/open kar diya/i);
    expect(ts.openedApps).toEqual(['calculator']);
    expect(ts.audit.entries).toContainEqual({ action: 'open_app', outcome: 'ok' });
  });

  it('accepts Hindi app commands and spoken Hindi confirmation', async () => {
    const prompt = await say('कैलकुलेटर खोलो');

    expect(prompt.json.intent).toBe('open_app');
    expect(ts.openedApps).toEqual([]);

    const opened = await say('हाँ');

    expect(opened.status).toBe(200);
    expect(opened.json.reply).toMatch(/open kar diya/i);
    expect(ts.openedApps).toEqual(['calculator']);
  });

  it('does not launch an app after the user cancels confirmation', async () => {
    await say('open notepad');

    const cancelled = await say('nahi');

    expect(cancelled.json.reply).toMatch(/cancel/i);
    expect(ts.openedApps).toEqual([]);
  });

  it('creates a file only after explicit confirmation', async () => {
    const prompt = await say('create file "Documents\\voice-note.txt"');
    const file = path.join(userFolder, 'Documents', 'voice-note.txt');

    expect(prompt.json.reply).toMatch(/haan.*nahi/i);
    await expect(readFile(file)).rejects.toMatchObject({ code: 'ENOENT' });

    const created = await say('haan');
    expect(created.status).toBe(200);
    expect(await readFile(file, 'utf8')).toBe('');
    expect(ts.audit.entries).toContainEqual({ action: 'create_file', outcome: 'ok' });
  });

  it('does not create a file when confirmation is denied', async () => {
    await say('create file "Documents\\cancelled.txt"');

    await say('nahi');

    await expect(readFile(path.join(userFolder, 'Documents', 'cancelled.txt'))).rejects.toMatchObject({
      code: 'ENOENT',
    });
  });

  it('does not create files outside the user folder', async () => {
    await say('create file "..\\outside.txt"');

    const response = await say('haan');

    expect(response.status).toBe(403);
    expect(ts.audit.entries).toContainEqual({ action: 'create_file', outcome: 'failed' });
  });

  it('saves and recalls only explicitly approved local memories', async () => {
    const saved = await say('remember that I prefer Hinglish');
    const recalled = await say('what do you remember?');

    expect(saved.json.reply).toMatch(/yaad rakhunga/);
    expect(saved.json.refresh).toBe(true);
    expect(recalled.json.reply).toContain('I prefer Hinglish');
    expect(ts.memories.list()).toHaveLength(1);
  });

  it('requires confirmation before forgetting a saved memory', async () => {
    const memory = ts.memories.create('Keep this unless I confirm');
    const prompt = await say('forget memory 1');
    expect(prompt.json.reply).toMatch(/delete karni hai/i);

    await say('nahi');
    expect(ts.memories.list()).toEqual([memory]);

    await say('forget memory 1');
    const removed = await say('haan');
    expect(removed.json.reply).toMatch(/delete kar di/i);
    expect(ts.memories.list()).toEqual([]);
  });

  it('adds a task from chat and asks the dashboard to refresh', async () => {
    const response = await say('add task buy milk');

    expect(response.status).toBe(200);
    expect(response.json.refresh).toBe(true);
    expect(ts.tasks.list().map((task) => task.title)).toEqual(['buy milk']);
  });

  it('persists and returns conversation turns and allows deleting a session', async () => {
    const created = await ts.request('POST', '/api/v1/chat/sessions', { body: {} });
    expect(created.status).toBe(201);
    const sessionId = created.json.id as string;

    const response = await ts.request('POST', '/api/v1/chat', {
      body: { message: 'hello', sessionId },
    });
    expect(response.status).toBe(200);
    expect(response.json.sessionId).toBe(sessionId);

    const detail = await ts.request('GET', `/api/v1/chat/sessions/${sessionId}`);
    expect(detail.json.messages.map((message: { role: string; content: string }) => [
      message.role,
      message.content,
    ])).toEqual([
      ['user', 'hello'],
      ['assistant', response.json.reply],
    ]);

    const removed = await ts.request('DELETE', `/api/v1/chat/sessions/${sessionId}`);
    expect(removed.status).toBe(204);
    expect((await ts.request('GET', `/api/v1/chat/sessions/${sessionId}`)).status).toBe(404);
  });

  it('does not accept an unknown chat session id', async () => {
    const response = await ts.request('POST', '/api/v1/chat', {
      body: { message: 'hello', sessionId: '00000000-0000-4000-8000-000000000000' },
    });
    expect(response.status).toBe(404);
  });
});