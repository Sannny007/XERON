import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { openDatabase, type SqliteDatabase } from '../src/db/connection.js';
import { runMigrations } from '../src/db/migrate.js';
import { SqliteChatSessionRepository } from '../src/modules/chat/session.repository.js';

let db: SqliteDatabase;
let sessions: SqliteChatSessionRepository;

beforeEach(() => {
  db = openDatabase(':memory:');
  runMigrations(db);
  sessions = new SqliteChatSessionRepository(db);
});

afterEach(() => db.close());

describe('SqliteChatSessionRepository', () => {
  it('persists turns, titles sessions from the first user message, and deletes messages with the session', () => {
    const created = sessions.create();
    sessions.appendTurn(created.id, 'hello XERON', 'Namaste!');

    const detail = sessions.get(created.id);
    expect(detail?.session.title).toBe('hello XERON');
    expect(detail?.session.messageCount).toBe(2);
    expect(detail?.messages.map(({ role, content }) => [role, content])).toEqual([
      ['user', 'hello XERON'],
      ['assistant', 'Namaste!'],
    ]);

    expect(sessions.remove(created.id)).toBe(true);
    expect(sessions.get(created.id)).toBeUndefined();
    expect(sessions.remove(created.id)).toBe(false);
  });

  it('stores assistant replies longer than the user input limit', () => {
    const created = sessions.create();
    const longReply = 'x'.repeat(1500);

    sessions.appendTurn(created.id, 'question', longReply);

    expect(sessions.get(created.id)?.messages[1]?.content).toBe(longReply);
  });
});
