import express, { type NextFunction, type Request, type Response } from 'express';
import { z } from 'zod';
import { CreateTaskSchema, UpdateTaskSchema } from '@xeron/contracts';
import { AppError } from '../../errors.js';
import type { AuditLog } from '../audit/audit.js';
import type { TaskRepository } from './task.repository.js';

// A task id from the URL is untrusted input: validate it before using it.
const IdSchema = z.uuid();

export function createTaskRouter(tasks: TaskRepository, audit: AuditLog): express.Router {
  const router = express.Router();

  router.get('/', (_req: Request, res: Response) => {
    res.json({ tasks: tasks.list() });
  });

  router.post('/', (req: Request, res: Response, next: NextFunction) => {
    const parsed = CreateTaskSchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send exactly { "title": "1 to 120 characters" }.'));
      return;
    }
    const task = tasks.create(parsed.data.title);
    audit.record('add_task', 'ok');
    res.status(201).json(task);
  });

  router.patch('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Task id is not valid.'));
      return;
    }
    const parsed = UpdateTaskSchema.safeParse(req.body);
    if (!parsed.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Send { "title"?: string, "done"?: boolean } (at least one).'));
      return;
    }
    const updated = tasks.update(id.data, parsed.data);
    if (!updated) {
      next(new AppError(404, 'NOT_FOUND', 'Task not found.'));
      return;
    }
    audit.record('update_task', 'ok');
    res.json(updated);
  });

  router.delete('/:id', (req: Request, res: Response, next: NextFunction) => {
    const id = IdSchema.safeParse(req.params.id);
    if (!id.success) {
      next(new AppError(400, 'VALIDATION_ERROR', 'Task id is not valid.'));
      return;
    }
    if (!tasks.remove(id.data)) {
      next(new AppError(404, 'NOT_FOUND', 'Task not found.'));
      return;
    }
    audit.record('delete_task', 'ok');
    res.status(204).end();
  });

  return router;
}