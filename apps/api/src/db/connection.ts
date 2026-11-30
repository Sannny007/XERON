import { createRequire } from "node:module";

export interface SqliteStatement {
  all(...params: unknown[]): unknown[];
  get(...params: unknown[]): unknown;
  run(...params: unknown[]): { changes: number | bigint; lastInsertRowid: number | bigint };
}

export interface SqliteDatabase {
  exec(sql: string): void;
  prepare(sql: string): SqliteStatement;
  close(): void;
}

type DatabaseConstructor = new (file: string) => SqliteDatabase;
const nodeRequire = createRequire(import.meta.url);

function resolveConstructor(): DatabaseConstructor {
  const mod = nodeRequire('node:sqlite') as Record<string, unknown>;
  const ctor = mod['Database'] ?? mod['DatabaseSync'];
  if(typeof ctor !== 'function') {
    throw new Error('node:sqlite does not export Database or DatabaseSync on this Node version.');
  }
  return ctor as DatabaseConstructor;
}

export function openDatabase(file: string): SqliteDatabase {
  const Ctor = resolveConstructor();
  const db = new Ctor(file);
  db.exec('PRAGMA journal_mode = WAL;');
  db.exec('PRAGMA foreign_keys = ON;');
  db.exec('PRAGMA busy_timeout = 3000;');
  return db;
}