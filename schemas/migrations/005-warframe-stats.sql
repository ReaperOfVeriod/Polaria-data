PRAGMA foreign_keys = ON;

CREATE TABLE warframe_stats (
  frame_id TEXT PRIMARY KEY REFERENCES warframes(frame_id) ON DELETE CASCADE,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  health REAL NOT NULL,
  shield REAL NOT NULL,
  armor REAL NOT NULL,
  energy REAL NOT NULL,
  sprint_speed REAL NOT NULL,
  payload_json TEXT NOT NULL
);

UPDATE game_meta SET value = '5' WHERE key = 'schema_version';
PRAGMA user_version = 5;
