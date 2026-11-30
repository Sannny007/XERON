import { beforeEach, describe, expect, it } from 'vitest';
import { openDatabase, type SqliteDatabase } from '../src/db/connection.js';
import { runMigrations } from '../src/db/migrate.js';
import { SqliteTaskRepository } from '../src/modules/tasks/task.sql.repository.js';

let db: SqliteDatabase;
let repo: SqliteTaskRepository;

beforeEach(() => {
  db = openDatabase(':memory:');
  runMigrations(db);
  repo = new SqliteTaskRepository(db);
});

describe('runMigrations', () => {
  it('is idempotent: a second run applies nothing', () => {
    expect(runMigrations(db)).toEqual([]);
  });
});

describe('SqliteTaskRepository', () => {
  it('creates and reads back a task', () => {
    const task = repo.create('Write threat model');
    expect(repo.get(task.id)).toEqual(task);
    expect(task.done).toBe(false);
  });

  it('lists tasks in creation order', () => {
    repo.create('one');
    repo.create('two');
    expect(repo.list().map((t) => t.title)).toEqual(['one', 'two']);
  });

  it('updates only the given fields', () => {
    const task = repo.create('keep this title');
    const updated = repo.update(task.id, { done: true });
    expect(updated?.title).toBe('keep this title');
    expect(updated?.done).toBe(true);
    expect(repo.get(task.id)?.done).toBe(true);
  });

  it('returns undefined when updating a missing task', () => {
    expect(repo.update('missing', { done: true })).toBeUndefined();
  });

  it('removes a task and reports whether it existed', () => {
    const task = repo.create('temp');
    expect(repo.remove(task.id)).toBe(true);
    expect(repo.remove(task.id)).toBe(false);
  });


  it('stores hostile text literally and does not execute it (SQL injection)', () => {
    const evil = "'); DROP TABLE tasks; --";
    const task = repo.create(evil);
    expect(repo.get(task.id)?.title).toBe(evil);
    expect(repo.list()).toHaveLength(1);
  });
  
  it('rejects an empty title at the database level', () => {
    expect(() => repo.create('')).toThrow();
  });
});