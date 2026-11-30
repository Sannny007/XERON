import { randomUUID } from "node:crypto";
import type { Task } from "@xeron/contracts";
import type { SqliteDatabase } from "../../db/connection.js";
import type { TaskPatch, TaskRepository } from "./task.repository.js";

interface TaskRow {
  id: string;
  title: string;
  done: number;
  created_at: string;
  updated_at: string;
}

const COLUMNS = 'id, title, done, created_at, updated_at';

function toTask(row: TaskRow): Task {
  return {
    id: row.id,
    title: row.title,
    done: row.done === 1,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

export class SqliteTaskRepository implements TaskRepository {
  constructor(private readonly db: SqliteDatabase) {}

  list(): Task[] {
    const rows = this.db
    .prepare(`SELECT ${COLUMNS} FROM tasks ORDER BY created_at ASC, rowid ASC`)
    .all() as TaskRow[];
    return rows.map(toTask);
  }

  get(id: string): Task | undefined {
    const row = this.db.prepare(`SELECT ${COLUMNS} FROM tasks WHERE id = ?`).get(id) as
    | TaskRow
    | undefined;
  return row ? toTask(row) : undefined;
  }

  create(title: string): Task {
    const now = new Date().toISOString();
    const id = randomUUID();
    this.db
      .prepare('INSERT INTO tasks (id, title, done, created_at, updated_at) VALUES (?, ?, 0, ?, ?)').run(id, title, now, now);
    return { id, title, done: false, createdAt: now, updatedAt: now };
  }

  update(id: string, patch: TaskPatch): Task | undefined {
    const existing = this.get(id);
    if (!existing) return undefined;

    const title = patch.title ?? existing.title;
    const done = patch.done ?? existing.done;
    const updatedAt = new Date().toISOString();

    this.db
      .prepare('UPDATE tasks SET title = ?, done = ?, updated_at = ? WHERE id = ?')
      .run(title, done ? 1 : 0, updatedAt, id);


      return { ...existing, title, done, updatedAt };
  }

  remove(id: string): boolean {
    const result = this.db.prepare('DELETE FROM tasks WHERE id = ?').run(id);
    return Number(result.changes) > 0;
  }
}