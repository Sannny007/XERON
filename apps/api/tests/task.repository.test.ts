import { describe, expect, it } from "vitest";
import { InMemoryTaskRepository } from "../src/modules/tasks/task.repository.js";

describe('InMemoryTaskRepository', () => {
  it('creates a task that is not done', () => {
    const repo = new InMemoryTaskRepository();
    const task = repo.create('Write threat model');
    expect(task.title).toBe('Write threat model');
    expect(task.done).toBe(false);
    expect(task.id).toHaveLength(36);
  });

  it('lists created task', () => {
    const repo = new InMemoryTaskRepository();
    repo.create('one');
    repo.create('two');
    expect(repo.list().map((t) => t.title)).toEqual(['one', 'two']);
  });

  it('updates only the given fields', () => {
    const repo = new InMemoryTaskRepository();
    const task = repo.create('keep this title');
    const updated = repo.update(task.id, { done: true });
    expect(updated?.title).toBe('keep this title');
    expect(updated?.done).toBe(true);
  });

  it('returns undefined when updating a missing task', () => {
    const repo = new InMemoryTaskRepository();
    expect(repo.update('missing', { done: true })).toBeUndefined();
  });

  it('removes a task and reports whether it existed', () => {
    const repo = new InMemoryTaskRepository();
    const task = repo.create('temp');
    expect(repo.remove(task.id)).toBe(true);
    expect(repo.remove(task.id)).toBe(false);
    expect(repo.get(task.id)).toBe(undefined);
  });

  it('does not let callers change stored data through a returned object', () => {
    const repo = new InMemoryTaskRepository();
    const task = repo.create('original');
    task.title = 'tampered';
    expect(repo.get(task.id)?.title).toBe('original');
  });
});