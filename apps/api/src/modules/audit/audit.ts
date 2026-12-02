import { appendFileSync, mkdirSync } from "node:fs";
import path from "node:path";

export interface AuditLog {
  record(action: string, outcome: string): void;
}

export class FileAuditLog implements AuditLog {
  constructor(private readonly file: string) {}

  record(action: string, outcome: string): void {
    try {
      mkdirSync(path.dirname(this.file), { recursive: true });
      appendFileSync(
        this.file,
        JSON.stringify({ time: new Date().toISOString(), action, outcome }) + '\n',
      );
    } catch {
      // Logging must never crash the server.
    }
  }
}

// Used in tests

export class MemoryAuditLog implements AuditLog {
  readonly entries: Array<{ action: string; outcome: string }> = [];

  record(action: string, outcome: string): void {
    this.entries.push({ action, outcome });
  }
}