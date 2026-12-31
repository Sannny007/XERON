import { z } from 'zod';

const envSchema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  XERON_API_HOST: z.literal('127.0.0.1').default('127.0.0.1'),
  XERON_API_PORT: z.coerce.number().int().min(0).max(65535).default(4800),
  GEMINI_API_KEY: z.string().optional(),
});

export interface AppConfig {
  env: 'development' | 'test' | 'production';
  host: '127.0.0.1';
  port: number;
  geminiApiKey: string;
}

export function loadConfig(source: NodeJS.ProcessEnv = process.env): AppConfig {
  const parsed = envSchema.safeParse(source);
  if (!parsed.success) {
    const details = parsed.error.issues
      .map((issue) => `${issue.path.join('.')}: ${issue.message}`)
      .join('; ');
    throw new Error(`Invalid configuration: ${details}`);
  }
  return {
    env: parsed.data.NODE_ENV,
    host: parsed.data.XERON_API_HOST,
    port: parsed.data.XERON_API_PORT,
    geminiApiKey: parsed.data.GEMINI_API_KEY ?? '',
  };
}
