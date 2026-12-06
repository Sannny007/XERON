ALTER TABLE memories
ADD COLUMN created_order INTEGER NOT NULL DEFAULT 0;

UPDATE memories
SET created_order = (
  SELECT COUNT(*)
  FROM memories AS earlier
  WHERE earlier.created_at < memories.created_at
     OR (
       earlier.created_at = memories.created_at
       AND earlier.id <= memories.id
     )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_memories_created_order
ON memories (created_order);
