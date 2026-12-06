import type {
  ChatResponse,
  ChatSessionDetail,
  ChatSessionSummary,
  Memory,
  Task,
} from "@xeron/contracts";

export interface Health {
  status: string;
  service: string;
  apiVersion: string;
  env: string;
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  timeoutMs = 4000,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers: Record<string, string> = {};
    let payload: string | undefined;
    if (body !== undefined) {
      headers['content-type'] = 'application/json';
      payload = JSON.stringify(body);
    }
    const res = await fetch(path, {
      method,
      cache: 'no-store',
      signal: controller.signal,
      headers,
      body: payload,
    });
    if (res.status === 204) return undefined as T;
    const data: unknown = await res.json().catch(() => null);
    if (!res.ok) {
      const message = (data as { error?: { message?: string } } | null)?.error?.message;
      throw new Error(message ?? 'Request failed');
    }
    return data as T;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  health: () => request<Health>('GET', '/api/v1/health'),
  listTasks: () => request<{ tasks: Task[] }>('GET', '/api/v1/tasks'),
  listMemories: () => request<{ memories: Memory[] }>('GET', '/api/v1/memories'),
  createMemory: (content: string) =>
    request<Memory>('POST', '/api/v1/memories', { content }),
  deleteMemory: (id: string) => request<void>('DELETE', `/api/v1/memories/${id}`),
  createTask: (title: string) => request<Task>('POST', '/api/v1/tasks', { title }),
  setDone: (id: string, done: boolean) => request<Task>('PATH', `/api/v1/tasks/${id}`, { done }),
  deleteTask: (id: string) => request<void>('DELETE', `/api/v1/tasks/${id}`),
  listChatSessions: () =>
    request<{ sessions: ChatSessionSummary[] }>('GET', '/api/v1/chat/sessions'),
  createChatSession: () =>
    request<ChatSessionSummary>('POST', '/api/v1/chat/sessions', {}),
  getChatSession: (id: string) =>
    request<ChatSessionDetail>('GET', `/api/v1/chat/sessions/${id}`),
  deleteChatSession: (id: string) =>
    request<void>('DELETE', `/api/v1/chat/sessions/${id}`),
  chat: (message: string, sessionId: string) =>
    request<ChatResponse>('POST', '/api/v1/chat', { message, sessionId }),
  speak: (text: string) =>
    request<void>('POST', '/api/v1/voice/speak', { text }, 65_000),
  stopSpeaking: () =>
    request<void>('POST', '/api/v1/voice/speak/stop', {}),
  async transcribe(audio: Blob): Promise<{ transcript: string }> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 30_000);
    try {
      const response = await fetch('/api/v1/voice/transcribe', {
        method: 'POST',
        cache: 'no-store',
        signal: controller.signal,
        headers: { 'content-type': 'audio/wav' },
        body: audio,
      });
      const data: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        const message = (data as { error?: { message?: string } } | null)?.error?.message;
        throw new Error(message ?? 'Speech recognition request failed');
      }
      if (
        typeof data !== 'object' ||
        data === null ||
        !('transcript' in data) ||
        typeof data.transcript !== 'string'
      ) {
        throw new Error('Speech recognition returned an invalid response');
      }
      return { transcript: data.transcript };
    } finally {
      clearTimeout(timer);
    }
  },
};