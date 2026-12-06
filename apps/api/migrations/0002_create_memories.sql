CREATE TABLE IF NOT EXISTS memories (
  id          TEXT PRIMARY KEY,
  content     TEXT NOT NULL CHECK (length(trim(content)) BETWEEN 1 AND 240),
  created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memories_created_at ON memories (created_at, id);
