import { readdir, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { SqliteDatabase } from "./connection.js";

const DEFAULT_DIR = fileURLToPath(new URL('../../migrations', import.meta.url));

const MIGRATION_NAME = /^\d{4}_[a-z0-9_]+\.sql$/;

export function runMigrations(db: SqliteDatabase, dir: string = DEFAULT_DIR): string[] {
  db.exec(
    'CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)',
  );

  const rows = db.prepare('SELECT name FROM schema_migrations').all() as { name: string }[];
  const applied = new Set(rows.map((row) => row.name));

  const files = readdirSync(dir)
  .filter((file) => MIGRATION_NAME.test(file))
  .sort();


  const ran: string[] = [];
  for (const file of files) {
    if (applied.has(file)) continue;

    const sql = readFileSync(path.join(dir, file), 'utf8');
    db.exec('BEGIN');
    try {
      db.exec(sql);
      db.prepare('INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)').run(
        file,
        new Date().toISOString(),
      );
      db.exec('COMMIT');
      ran.push(file);
    } catch (error) {
      db.exec('ROLLBACK');
      throw new Error(`MIGRATION ${file} failed: ${String(error)}`);
    }
  }
  return ran;
}