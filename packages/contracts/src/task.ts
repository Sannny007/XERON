import { z } from 'zod';

const titleSchema = z.string().trim().min(1).max(120);

export const TaskSchema = z.object({
  id: z.string().uuid(),
  title: titleSchema,
  done: z.boolean(),
  createdAt: z.string().datetime(),
  updatedAt: z.string().datetime(),
});

export const CreateTaskSchema = z.object({ title: titleSchema }).strict();

export const UpdateTaskSchema = z.object({
  title: titleSchema.optional(),
  done: z.boolean().optional(),
})
.strict()
.refine((value) => value.title !== undefined || value.done !== undefined, {
  message: 'At least one field must be provided.',
});

export type Task = z.infer<typeof TaskSchema>;
export type CreateTaskInput = z.infer<typeof CreateTaskSchema>;
export type UpdateTaskInput = z.infer<typeof UpdateTaskSchema>;