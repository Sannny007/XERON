import { randomUUID } from 'node:crypto';
import type { Memory } from '@xeron/contracts';

export interface MemoryRepository {
  list(): Memory[];
  create(content: string): Memory;
  remove(id: string): boolean;
}

export class InMemoryMemoryRepository implements MemoryRepository {
  private readonly memories = new Map<string, Memory>();

  list(): Memory[] {
    return [...this.memories.values()].map((memory) => ({ ...memory }));
  }

  create(content: string): Memory {
    const memory = {
      id: randomUUID(),
      content: content.trim(),
      createdAt: new Date().toISOString(),
    };
    this.memories.set(memory.id, memory);
    return { ...memory };
  }

  remove(id: string): boolean {
    return this.memories.delete(id);
  }
}
