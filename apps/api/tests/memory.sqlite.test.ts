import { beforeEach, describe, expect, it } from 'vitest';
import { openDatabase, type SqliteDatabase } from '../src/db/connection.js';
import { runMigrations } from '../src/db/migrate.js';
import { SqliteMemoryRepository } from '../src/modules/memory/memory.sql.repository.js';

let db: SqliteDatabase;
let memories: SqliteMemoryRepository;

beforeEach(() => {
  db = openDatabase(':memory:');
  runMigrations(db);
  memories = new SqliteMemoryRepository(db);
});

describe('SqliteMemoryRepository', () => {
  it('persists approved text, lists in insertion order, and deletes by id', () => {
    const first = memories.create(' I like Hinglish ');
    const second = memories.create('Keep replies concise');

    expect(first.content).toBe('I like Hinglish');
    expect(memories.list()).toEqual([first, second]);
    expect(memories.remove(first.id)).toBe(true);
    expect(memories.remove(first.id)).toBe(false);
    expect(memories.list()).toEqual([second]);
  });

  it('stores hostile text literally without executing it', () => {
    const hostile = memories.create("'); DROP TABLE memories; --");

    expect(memories.list()).toEqual([hostile]);
    expect(memories.create('still available').content).toBe('still available');
  });
});
