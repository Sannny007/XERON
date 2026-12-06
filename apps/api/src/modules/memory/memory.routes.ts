import express, { type NextFunction, type Request, type Response } from 'express';
import { CreateMemorySchema } from '@xeron/contracts';
import { z } from 'zod';
import { AppError } from '../../errors.js';
import type { AuditLog } from '../audit/audit.js';
import type { MemoryRepository } from './memory.repository.js';

const IdSchema = z.uuid();

export function createMemoryRouter(memories: MemoryRepository, audit: AuditLog): express.Router {
  const router = express.Router();

  router.get('/', (_req: Request, res: Response) => {
    res.json({ memories: memories.list() });
  });

  router.post('/', (req: Request, res: Response, next: NextFunction) => {
    const parsed = CreateMemorySchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send { "content": "1 to 240 characters" }.'));
      return;
    }
    const memory = memories.create(parsed.data.content);
    audit.record('create_memory', 'ok');
    res.status(201).json(memory);
  });

  router.delete('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Memory id is not valid.'));
      return;
    }
    if (!memories.remove(id.data)) {
      next(new AppError(404, 'NOT_FOUND', 'Memory not found.'));
      return;
    }
    audit.record('delete_memory', 'ok');
    res.status(204).end();
  });

  return router;
}
