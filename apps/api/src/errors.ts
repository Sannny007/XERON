export class AppError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message string,
  ) {
    super(message);
    this.name = 'AppError';
  }
}

export interface Errorbody {
  error: {
    code: string;
    message: string;
  };
}

export function toErrorBody(code: string, message: string): Errorbody {
  return { error: {code, message} };
}