import express, { type NextFunction, type Request, type Response } from 'express';
import { ChatRequestSchema } from '@xeron/contracts';
import { AppError } from '../../errors.js';
import type { ChatService } from './chat.service.js';

export function createChatRouter(chat: ChatService): express.Router {
  const router = express.Router();

  router.post('/', (req: Request, res: Response, next: NextFunction) => {
    const parsed = ChatRequestSchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send exactly { "message": "text" } (1 to 1000 characters).'));
      return;
    }
    res.json(chat.handle(parsed.data.message));
  });

  return router;
}