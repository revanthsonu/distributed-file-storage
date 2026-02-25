-- Distributed File Storage System Schema

CREATE TABLE IF NOT EXISTS nodes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  host TEXT NOT NULL,
  port INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'online' CHECK(status IN ('online', 'offline', 'degraded')),
  role TEXT NOT NULL DEFAULT 'follower' CHECK(role IN ('leader', 'follower', 'candidate')),
  region TEXT NOT NULL,
  capacity_bytes INTEGER NOT NULL DEFAULT 10737418240,
  used_bytes INTEGER NOT NULL DEFAULT 0,
  last_heartbeat TEXT DEFAULT (datetime('now')),
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  size INTEGER NOT NULL,
  hash TEXT NOT NULL,
  mime_type TEXT DEFAULT 'application/octet-stream',
  chunk_count INTEGER NOT NULL DEFAULT 1,
  replication_factor INTEGER NOT NULL DEFAULT 2,
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'degraded', 'unavailable', 'uploading')),
  uploaded_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_id INTEGER NOT NULL,
  chunk_index INTEGER NOT NULL,
  size INTEGER NOT NULL,
  hash TEXT NOT NULL,
  FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE,
  UNIQUE(file_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS replicas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chunk_id INTEGER NOT NULL,
  node_id INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'syncing', 'lost')),
  created_at TEXT DEFAULT (datetime('now')),
  FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
  FOREIGN KEY (node_id) REFERENCES nodes(id),
  UNIQUE(chunk_id, node_id)
);

CREATE TABLE IF NOT EXISTS operations_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL CHECK(type IN ('upload', 'download', 'delete', 'replicate', 'rebalance', 'failover', 'election', 'node_kill', 'node_restart')),
  file_id INTEGER,
  node_id INTEGER,
  details TEXT,
  status TEXT NOT NULL DEFAULT 'success' CHECK(status IN ('success', 'failed', 'in_progress')),
  timestamp TEXT DEFAULT (datetime('now')),
  FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE SET NULL,
  FOREIGN KEY (node_id) REFERENCES nodes(id) ON DELETE SET NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_replicas_chunk ON replicas(chunk_id);
CREATE INDEX IF NOT EXISTS idx_replicas_node ON replicas(node_id);
CREATE INDEX IF NOT EXISTS idx_chunks_file ON chunks(file_id);
CREATE INDEX IF NOT EXISTS idx_ops_timestamp ON operations_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_ops_type ON operations_log(type);
CREATE INDEX IF NOT EXISTS idx_files_status ON files(status);
CREATE INDEX IF NOT EXISTS idx_nodes_status ON nodes(status);
