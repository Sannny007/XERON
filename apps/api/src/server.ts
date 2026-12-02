import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp } from './app.js';
import { loadConfig } from './config.js';
import { openDatabase } from './db/connection.js';
import { runMigrations } from './db/migrate.js';
import { FileAuditLog } from './modules/audit/audit.js';
import { SqliteTaskRepository } from './modules/tasks/task.sqlite.repository.js';

const config = loadConfig();

// <repo>/data is git-ignored: the database and the audit log live there.
const dataDir = fileURLToPath(new URL('../../../data', import.meta.url));
mkdirSync(dataDir, { recursive: true });

const db = openDatabase(path.join(dataDir, 'xeron.db'));
const applied = runMigrations(db);

const app = createApp(config, {
  tasks: new SqliteTaskRepository(db),
  audit: new FileAuditLog(path.join(dataDir, 'audit.log')),
});

const server = app.listen(config.port, config.host, () => {
  console.log(
    JSON.stringify({
      level: 'info',
      msg: 'xeron-api listening',
      host: config.host,
      port: config.port,
      migrationsApplied: applied,
    }),
  );
});

function shutdown(signal: string): void {
  console.log(JSON.stringify({ level: 'info', msg: 'shutting down', signal }));
  server.close(() => {
    db.close();
    process.exit(0);
  });
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));