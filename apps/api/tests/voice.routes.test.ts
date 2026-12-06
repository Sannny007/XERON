import { afterEach, describe, expect, it } from 'vitest';
import { startTestServer, type TestServer } from './helpers/server.js';

let server: TestServer | undefined;

afterEach(async () => {
  await server?.close();
  server = undefined;
});

describe('POST /api/v1/voice/transcribe', () => {
  it('passes WAV bytes to the local transcriber and returns its transcript', async () => {
    const audio = Buffer.from('RIFF-example-wave-data');
    let received: Buffer | undefined;
    server = await startTestServer({
      transcribe: async (value) => {
        received = value;
        return 'namaste xeron';
      },
    });

    const response = await server.request(
      'POST',
      '/api/v1/voice/transcribe',
      {
        headers: { 'content-type': 'audio/wav' },
        raw: audio,
      },
    );

    expect(response.status).toBe(200);
    expect(response.json).toEqual({ transcript: 'namaste xeron' });
    expect(received).toEqual(audio);
  });

  it('rejects non-WAV content types', async () => {
    server = await startTestServer();
    const response = await server.request(
      'POST',
      '/api/v1/voice/transcribe',
      {
        headers: { 'content-type': 'application/octet-stream' },
        raw: 'not parsed as wav',
      },
    );

    expect(response.status).toBe(415);
    expect(response.json.error.code).toBe('UNSUPPORTED_AUDIO');
  });

  it('rejects audio bodies larger than the local limit', async () => {
    server = await startTestServer();
    const response = await server.request(
      'POST',
      '/api/v1/voice/transcribe',
      {
        headers: { 'content-type': 'audio/wav' },
        raw: Buffer.alloc(1024 * 1024 + 1),
      },
    );

    expect(response.status).toBe(413);
  });
});

describe('POST /api/v1/voice/speak', () => {
  it('passes validated text to the local voice service', async () => {
    const spoken: string[] = [];
    server = await startTestServer({
      speak: async (text) => {
        spoken.push(text);
      },
    });

    const response = await server.request(
      'POST',
      '/api/v1/voice/speak',
      { body: { text: 'Namaste Sir' } },
    );

    expect(response.status).toBe(204);
    expect(spoken).toEqual(['Namaste Sir']);
  });

  it('rejects speech text over the temporary local voice limit', async () => {
    let spoken = false;
    server = await startTestServer({
      speak: async () => {
        spoken = true;
      },
    });

    const response = await server.request(
      'POST',
      '/api/v1/voice/speak',
      { body: { text: 'x'.repeat(501) } },
    );

    expect(response.status).toBe(400);
    expect(response.json.error.code).toBe('INVALID_SPEECH_TEXT');
    expect(spoken).toBe(false);
  });

  it('stops local speech through the explicit stop endpoint', async () => {
    let stopped = false;
    server = await startTestServer({
      stopSpeaking: async () => {
        stopped = true;
      },
    });

    const response = await server.request(
      'POST',
      '/api/v1/voice/speak/stop',
      { body: {} },
    );

    expect(response.status).toBe(204);
    expect(stopped).toBe(true);
  });
});
