import { mkdirSync, existsSync } from 'node:fs';
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { loadConfig } from "./config.js";
import { openDatabase } from "./db/connection.js";
import { runMigrations } from "./db/migrate.js";
import { FileAuditLog } from "./modules/audit/audit.js";
import { SqliteTaskRepository } from "./modules/tasks/task.sql.repository.js";
import { createLocalVoiceService } from "./modules/voice/voice.transcriber.js";
import { createWindowsActions } from "./modules/windows/windows.actions.js";
import { createWindowsFileActions } from "./modules/windows/windows.files.js";
import { SqliteMemoryRepository } from "./modules/memory/memory.sql.repository.js";
import { SqliteChatSessionRepository } from "./modules/chat/session.repository.js";
import { loadEnvFile } from "node:process";

const envPath = fileURLToPath(new URL("../../../.env", import.meta.url));

if (existsSync(envPath)) {
  loadEnvFile(envPath);
}
const config = loadConfig();

const dataDir = fileURLToPath(new URL("../../../data", import.meta.url));
mkdirSync(dataDir, { recursive: true });

const db = openDatabase(path.join(dataDir, "xeron.db"));
const applied = runMigrations(db);

const app = createApp(config, {
  tasks: new SqliteTaskRepository(db),
  audit: new FileAuditLog(path.join(dataDir, "audit.log")),
  voice: createLocalVoiceService(),
  windows: createWindowsActions(),
  windowsFiles: createWindowsFileActions(),
  memories: new SqliteMemoryRepository(db),
  chatSessions: new SqliteChatSessionRepository(db),
});

const server = app.listen(config.port, config.host, () => {
  console.log(
    JSON.stringify({
      level: "info",
      msg: "xeron-api listening",
      host: config.host,
      port: config.port,
      migrationsApplied: applied,
    }),
  );
});

function shutdown(signal: string): void {
  console.log(JSON.stringify({ level: "info", msg: "shutting down", signal }));
  server.close(() => {
    db.close();
    process.exit(0);
  });
}

process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
