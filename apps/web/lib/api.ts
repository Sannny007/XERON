import type { ChatResponse, Task } from "@xeron/contracts";

export interface Health {
  status: string;
  service: string;
  apiVersion: string;
  env: string;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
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
  createTask: (title: string) => request<Task>('POST', '/api/v1/tasks', { title }),
  setDone: (id: string, done: boolean) => request<Task>('PATH', `/api/v1/tasks/${id}`, { done }),
  deleteTask: (id: string) => request<void>('DELETE', `/api/v1/tasks/${id}`),
  chat: (message: string) => request<ChatResponse>('POST', '/api/v1/chat', { message }),
};