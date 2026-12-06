import { spawn, type ChildProcess } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { AppError } from '../../errors.js';
import type { VoiceTranscriber } from './voice.routes.js';

const REPOSITORY_ROOT = path.resolve(
  fileURLToPath(new URL('../../../../../', import.meta.url)),
);
const AI_ENGINE_DIR = path.join(REPOSITORY_ROOT, 'services', 'ai-engine');
const PYTHON_PATH =
  process.env.XERON_PYTHON_PATH ??
  path.join(AI_ENGINE_DIR, '.venv', 'Scripts', 'python.exe');
const CHECKPOINT_PATH =
  process.env.XERON_STT_CHECKPOINT ??
  'D:\\XERON-DATA\\stt-hi-overfit-test\\run-001\\checkpoint_final.pt';
const TOKENIZER_PATH =
  process.env.XERON_STT_TOKENIZER ??
  'D:\\XERON-DATA\\stt-hi-overfit-test\\run-001\\tokenizer.json';
const SPEAK_SCRIPT = path.join(REPOSITORY_ROOT, 'services', 'voice-engine', 'speak.ps1');
const MAX_PROCESS_OUTPUT = 8192;
const PROCESS_TIMEOUT_MS = 30_000;
const MAX_SPEECH_TEXT = 500;

export function createLocalVoiceService(): VoiceTranscriber {
  let activeSpeaker: ChildProcess | undefined;
  const stoppedSpeakers = new WeakSet<ChildProcess>();

  return {
    transcribe(audio) {
      return new Promise((resolve, reject) => {
        const child = spawn(
          PYTHON_PATH,
          [
            '-m',
            'xeron_ai.transcribe_wav',
            '--checkpoint',
            CHECKPOINT_PATH,
            '--tokenizer',
            TOKENIZER_PATH,
          ],
          {
            cwd: AI_ENGINE_DIR,
            windowsHide: true,
            stdio: ['pipe', 'pipe', 'pipe'],
          },
        );

        let output = '';
        let errorOutput = '';
        let settled = false;
        const timeout = setTimeout(() => {
          child.kill();
          finish(new AppError(504, 'VOICE_TIMEOUT', 'Speech recognition timed out.'));
        }, PROCESS_TIMEOUT_MS);

        const finish = (error?: Error, transcript?: string) => {
          if (settled) return;
          settled = true;
          clearTimeout(timeout);
          if (error) {
            reject(error);
          } else {
            resolve(transcript ?? '');
          }
        };

        child.stdout.setEncoding('utf8');
        child.stderr.setEncoding('utf8');
        child.stdout.on('data', (chunk: string) => {
          output += chunk;
          if (output.length > MAX_PROCESS_OUTPUT) {
            child.kill();
            finish(new AppError(502, 'VOICE_OUTPUT_INVALID', 'Speech recognizer returned too much output.'));
          }
        });
        child.stderr.on('data', (chunk: string) => {
          errorOutput = (errorOutput + chunk).slice(-MAX_PROCESS_OUTPUT);
        });
        child.on('error', () => {
          finish(new AppError(503, 'VOICE_ENGINE_UNAVAILABLE', 'Local speech recognition is unavailable.'));
        });
        child.stdin.on('error', () => {
          finish(new AppError(503, 'VOICE_ENGINE_UNAVAILABLE', 'Could not send audio to local speech recognition.'));
        });
        child.on('close', (code) => {
          if (settled) return;
          if (stoppedSpeakers.has(child)) {
            finish();
            return;
          }
          if (code !== 0) {
            if (errorOutput) {
              console.error(JSON.stringify({
                level: 'error',
                msg: 'local speech recognizer failed',
                detail: errorOutput,
              }));
            }
            finish(new AppError(503, 'VOICE_ENGINE_FAILED', 'Local speech recognition failed.'));
            return;
          }

          let result: unknown;
          try {
            result = JSON.parse(output);
          } catch {
            finish(new AppError(502, 'VOICE_OUTPUT_INVALID', 'Speech recognizer returned an invalid response.'));
            return;
          }

          if (
            typeof result !== 'object' ||
            result === null ||
            !('transcript' in result) ||
            typeof result.transcript !== 'string'
          ) {
            finish(new AppError(502, 'VOICE_OUTPUT_INVALID', 'Speech recognizer returned an invalid response.'));
            return;
          }

          finish(undefined, result.transcript);
        });

        child.stdin.end(audio);
      });
    },
    speak(text) {
      if (!text.trim() || text.length > MAX_SPEECH_TEXT) {
        return Promise.reject(
          new AppError(400, 'INVALID_SPEECH_TEXT', 'Speech text must contain 1 to 500 characters.'),
        );
      }

      return new Promise((resolve, reject) => {
        const previousSpeaker = activeSpeaker;
        if (previousSpeaker && !previousSpeaker.killed) {
          stoppedSpeakers.add(previousSpeaker);
          previousSpeaker.kill();
        }
        const child = spawn(
          'powershell.exe',
          ['-NoProfile', '-File', SPEAK_SCRIPT, '-Text', text],
          {
            cwd: REPOSITORY_ROOT,
            windowsHide: true,
            stdio: ['ignore', 'ignore', 'pipe'],
          },
        );
        activeSpeaker = child;
        let errorOutput = '';
        let settled = false;
        const timeout = setTimeout(() => {
          child.kill();
          finish(new AppError(504, 'SPEECH_TIMEOUT', 'Local speech playback timed out.'));
        }, 60_000);

        const finish = (error?: Error) => {
          if (settled) return;
          settled = true;
          clearTimeout(timeout);
          if (activeSpeaker === child) activeSpeaker = undefined;
          if (error) reject(error);
          else resolve();
        };

        child.stderr.setEncoding('utf8');
        child.stderr.on('data', (chunk: string) => {
          errorOutput = (errorOutput + chunk).slice(-MAX_PROCESS_OUTPUT);
        });
        child.on('error', () => {
          finish(new AppError(503, 'SPEECH_ENGINE_UNAVAILABLE', 'Local speech playback is unavailable.'));
        });
        child.on('close', (code) => {
          if (settled) return;
          if (code !== 0) {
            if (errorOutput) {
              console.error(JSON.stringify({
                level: 'error',
                msg: 'local speech playback failed',
                detail: errorOutput,
              }));
            }
            finish(new AppError(503, 'SPEECH_ENGINE_FAILED', 'Local speech playback failed.'));
            return;
          }
          finish();
        });
      });
    },
    async stopSpeaking() {
      const child = activeSpeaker;
      if (child && !child.killed) {
        stoppedSpeakers.add(child);
        child.kill();
      }
    },
  };
}
