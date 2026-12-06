import { randomUUID } from 'node:crypto';
import type { Memory } from '@xeron/contracts';
import type { SqliteDatabase } from '../../db/connection.js';
import type { MemoryRepository } from './memory.repository.js';

interface MemoryRow {
  id: string;
  content: string;
  created_at: string;
}

function toMemory(row: MemoryRow): Memory {
  return { id: row.id, content: row.content, createdAt: row.created_at };
}

export class SqliteMemoryRepository implements MemoryRepository {
  constructor(private readonly db: SqliteDatabase) {}

  list(): Memory[] {
    const rows = this.db
      .prepare('SELECT id, content, created_at FROM memories ORDER BY created_order ASC')
      .all() as MemoryRow[];
    return rows.map(toMemory);
  }

  create(content: string): Memory {
    const id = randomUUID();
    const createdAt = new Date().toISOString();
    this.db
      .prepare(`
        INSERT INTO memories (id, content, created_at, created_order)
        SELECT ?, ?, ?, COALESCE(MAX(created_order), 0) + 1
        FROM memories
      `)
      .run(id, content.trim(), createdAt);
    return { id, content: content.trim(), createdAt };
  }

  remove(id: string): boolean {
    const result = this.db.prepare('DELETE FROM memories WHERE id = ?').run(id);
    return Number(result.changes) > 0;
  }
}
