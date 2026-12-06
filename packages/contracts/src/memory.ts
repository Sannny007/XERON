import { z } from 'zod';

const memoryContentSchema = z.string().trim().min(1).max(240);

export const MemorySchema = z.object({
  id: z.string().uuid(),
  content: memoryContentSchema,
  createdAt: z.string().datetime(),
});

export const CreateMemorySchema = z.object({
  content: memoryContentSchema,
}).strict();

export type Memory = z.infer<typeof MemorySchema>;
export type CreateMemoryInput = z.infer<typeof CreateMemorySchema>;
