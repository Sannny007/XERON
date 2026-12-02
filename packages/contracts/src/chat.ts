import { z } from "zod";

export const ChatRequestSchema = z.object({ message: z.string().trim().min(1).max(1000) }).strict();

export type ChatRequest = z.infer<typeof ChatRequestSchema>;

export interface ChatResponse {
  reply: string;
  intent: string;
  refresh: boolean;
}