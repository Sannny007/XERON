import { randomUUID } from 'node:crypto';
import type { ChatSessionDetail, ChatSessionMessage, ChatSessionSummary } from '@xeron/contracts';
import type { SqliteDatabase } from '../../db/connection.js';

export interface ChatSessionRepository {
  create(): ChatSessionSummary;
  list(): ChatSessionSummary[];
  get(id: string): ChatSessionDetail | undefined;
  appendTurn(id: string, userMessage: string, assistantMessage: string): void;
  remove(id: string): boolean;
}

interface SessionRow {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

interface MessageRow {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

function toSummary(row: SessionRow): ChatSessionSummary {
  return {
    id: row.id,
    title: row.title,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
    messageCount: row.message_count,
  };
}

export class SqliteChatSessionRepository implements ChatSessionRepository {
  constructor(private readonly db: SqliteDatabase) {}

  create(): ChatSessionSummary {
    const now = new Date().toISOString();
    const id = randomUUID();
    this.db.prepare(
      'INSERT INTO chat_sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)',
    ).run(id, 'New conversation', now, now);
    return { id, title: 'New conversation', createdAt: now, updatedAt: now, messageCount: 0 };
  }

  list(): ChatSessionSummary[] {
    const rows = this.db.prepare(`
      SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count
      FROM chat_sessions s
      LEFT JOIN chat_messages m ON m.session_id = s.id
      GROUP BY s.id
      ORDER BY s.updated_at DESC, s.id DESC
    `).all() as SessionRow[];
    return rows.map(toSummary);
  }

  get(id: string): ChatSessionDetail | undefined {
    const row = this.db.prepare(`
      SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count
      FROM chat_sessions s
      LEFT JOIN chat_messages m ON m.session_id = s.id
      WHERE s.id = ?
      GROUP BY s.id
    `).get(id) as SessionRow | undefined;
    if (!row) return undefined;
    const messages = this.db.prepare(`
      SELECT id, role, content, created_at
      FROM chat_messages
      WHERE session_id = ?
      ORDER BY created_at ASC, rowid ASC
    `).all(id) as MessageRow[];
    const mapped: ChatSessionMessage[] = messages.map((message) => ({
      id: message.id,
      role: message.role,
      content: message.content,
      createdAt: message.created_at,
    }));
    return { session: toSummary(row), messages: mapped };
  }

  appendTurn(id: string, userMessage: string, assistantMessage: string): void {
    const now = new Date().toISOString();
    this.db.exec('BEGIN');
    try {
      const session = this.db.prepare('SELECT title FROM chat_sessions WHERE id = ?').get(id) as
        | { title: string }
        | undefined;
      if (!session) throw new Error('Chat session does not exist.');

      this.db.prepare(
        'INSERT INTO chat_messages (id, session_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)',
      ).run(randomUUID(), id, 'user', userMessage, now);
      this.db.prepare(
        'INSERT INTO chat_messages (id, session_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)',
      ).run(randomUUID(), id, 'assistant', assistantMessage, now);

      const title = session.title === 'New conversation'
        ? userMessage.trim().slice(0, 120)
        : session.title;
      this.db.prepare('UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?')
        .run(title, now, id);
      this.db.exec('COMMIT');
    } catch (error) {
      this.db.exec('ROLLBACK');
      throw error;
    }
  }

  remove(id: string): boolean {
    return Number(this.db.prepare('DELETE FROM chat_sessions WHERE id = ?').run(id).changes) > 0;
  }
}

export class InMemoryChatSessionRepository implements ChatSessionRepository {
  private readonly sessions = new Map<string, ChatSessionDetail>();

  create(): ChatSessionSummary {
    const now = new Date().toISOString();
    const session = {
      id: randomUUID(),
      title: 'New conversation',
      createdAt: now,
      updatedAt: now,
      messageCount: 0,
    };
    this.sessions.set(session.id, { session, messages: [] });
    return { ...session };
  }

  list(): ChatSessionSummary[] {
    return [...this.sessions.values()]
      .map(({ session }) => ({ ...session }))
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  }

  get(id: string): ChatSessionDetail | undefined {
    const detail = this.sessions.get(id);
    return detail
      ? { session: { ...detail.session }, messages: detail.messages.map((message) => ({ ...message })) }
      : undefined;
  }

  appendTurn(id: string, userMessage: string, assistantMessage: string): void {
    const detail = this.sessions.get(id);
    if (!detail) throw new Error('Chat session does not exist.');
    const now = new Date().toISOString();
    const append = (role: 'user' | 'assistant', content: string): ChatSessionMessage => ({
      id: randomUUID(),
      role,
      content,
      createdAt: now,
    });
    detail.messages.push(append('user', userMessage), append('assistant', assistantMessage));
    detail.session.messageCount = detail.messages.length;
    detail.session.updatedAt = now;
    if (detail.session.title === 'New conversation') {
      detail.session.title = userMessage.trim().slice(0, 120);
    }
  }

  remove(id: string): boolean {
    return this.sessions.delete(id);
  }
}
