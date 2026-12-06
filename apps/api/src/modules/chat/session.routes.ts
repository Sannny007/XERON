import express, { type NextFunction, type Request, type Response } from 'express';
import { z } from 'zod';
import { AppError } from '../../errors.js';
import type { ChatSessionRepository } from './session.repository.js';

const IdSchema = z.uuid();

export function createChatSessionRouter(sessions: ChatSessionRepository): express.Router {
  const router = express.Router();

  router.get('/', (_req: Request, res: Response) => {
    res.json({ sessions: sessions.list() });
  });

  router.post('/', (_req: Request, res: Response) => {
    res.status(201).json(sessions.create());
  });

  router.get('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Chat session id is not valid.'));
      return;
    }
    const session = sessions.get(id.data);
    if (!session) {
      next(new AppError(404, 'NOT_FOUND', 'Chat session not found.'));
      return;
    }
    res.json(session);
  });

  router.delete('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Chat session id is not valid.'));
      return;
    }
    if (!sessions.remove(id.data)) {
      next(new AppError(404, 'NOT_FOUND', 'Chat session not found.'));
      return;
    }
    res.status(204).end();
  });

  return router;
}
