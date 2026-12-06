import express, { type NextFunction, type Request, type Response } from 'express';
import { AppError } from '../../errors.js';

export interface VoiceTranscriber {
  transcribe(audio: Buffer): Promise<string>;
  speak(text: string): Promise<void>;
  stopSpeaking(): Promise<void>;
}

export function createVoiceRouter(transcriber: VoiceTranscriber): express.Router {
  const router = express.Router();

  router.post(
    '/speak',
    express.json({ limit: '2kb' }),
    (req: Request, res: Response, next: NextFunction) => {
      if (!req.is('application/json')) {
        next(new AppError(415, 'UNSUPPORTED_MEDIA_TYPE', 'Content-Type must be application/json.'));
        return;
      }
      const body: unknown = req.body;
      if (
        typeof body !== 'object' ||
        body === null ||
        !('text' in body) ||
        typeof body.text !== 'string'
      ) {
        next(new AppError(400, 'INVALID_SPEECH_TEXT', 'Send exactly { "text": "..." }.'));
        return;
      }
      if (!body.text.trim() || body.text.length > 500) {
        next(new AppError(400, 'INVALID_SPEECH_TEXT', 'Speech text must contain 1 to 500 characters.'));
        return;
      }

      void transcriber.speak(body.text).then(() => res.status(204).end(), next);
    },
  );

  router.post(
    '/speak/stop',
    express.json({ limit: '1kb' }),
    (req: Request, res: Response, next: NextFunction) => {
      if (!req.is('application/json')) {
        next(new AppError(415, 'UNSUPPORTED_MEDIA_TYPE', 'Content-Type must be application/json.'));
        return;
      }
      void transcriber.stopSpeaking().then(() => res.status(204).end(), next);
    },
  );

  router.post(
    '/transcribe',
    express.raw({ type: 'audio/wav', limit: '1mb' }),
    (req: Request, res: Response, next: NextFunction) => {
      if (!Buffer.isBuffer(req.body) || req.body.length === 0) {
        next(new AppError(415, 'UNSUPPORTED_AUDIO', 'Send a non-empty audio/wav body.'));
        return;
      }

      void transcriber.transcribe(req.body).then(
        (transcript) => res.json({ transcript }),
        next,
      );
    },
  );

  return router;
}
