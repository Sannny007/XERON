import { randomUUID } from 'node:crypto';
import type { Task } from '@xeron/contracts';

export interface TaskPatch {
  title?: string | undefined;
  done?: boolean | undefined;
}

export interface TaskRepository {
  list(): Task[];
  get(id: string): Task | undefined;
  create(title: string): Task;
  update(id: string, patch: TaskPatch): Task | undefined;
  remove(id: string): boolean;
}

export class InMemoryTaskRepository implements TaskRepository {
  private readonly tasks = new Map<string, Task>();

  list(): Task[] {
    return [...this.tasks.values()].map((task) => ({ ...task }));
  }

  get(id: string): Task | undefined {
    const task = this.tasks.get(id);
    return task ? { ...task } : undefined;
  }

  create(title: string): Task {
    const now = new Date().toISOString();
    const task: Task = {
      id: randomUUID(),
      title,
      done: false,
      createdAt: now,
      updatedAt: now,
    };
    this.tasks.set(task.id, task);
    return { ...task };
  }

    update(id: string, patch: TaskPatch): Task | undefined {
    const existing = this.tasks.get(id);
    if(!existing) return undefined;
    const updated: Task = {
      ...existing,
      title: patch.title ?? existing.title,
      done: patch.done ?? existing.done,
      updatedAt: new Date().toISOString(),
    };
    this.tasks.set(id, updated);
    return { ...updated };
  }

  remove(id: string): boolean {
    return this.tasks.delete(id);
  }
}