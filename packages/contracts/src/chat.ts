import { z } from "zod";

export const ChatRequestSchema = z.object({
  message: z.string().trim().min(1).max(1000),
  sessionId: z.uuid().optional(),
}).strict();

export type ChatRequest = z.infer<typeof ChatRequestSchema>;

export interface ChatSessionSummary {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messageCount: number;
}

export interface ChatSessionMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
}

export interface ChatSessionDetail {
  session: ChatSessionSummary;
  messages: ChatSessionMessage[];
}

export interface ChatResponse {
  reply: string;
  intent: string;
  refresh: boolean;
  sessionId: string;
}