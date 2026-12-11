import { z } from "zod";

// Where a message came from. Recognized speech ("voice") must never confirm a
// consequential action; typed text ("text") or a physical key press ("key") may.
export const ChatChannelSchema = z.enum(["text", "voice", "key"]);
export type ChatChannel = z.infer<typeof ChatChannelSchema>;

export const ChatRequestSchema = z.object({
  message: z.string().trim().min(1).max(1000),
  sessionId: z.uuid().optional(),
  channel: ChatChannelSchema.optional(),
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