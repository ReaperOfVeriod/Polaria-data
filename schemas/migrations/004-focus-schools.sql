PRAGMA foreign_keys = ON;

CREATE TABLE focus_schools (
  school_id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  display_order INTEGER NOT NULL UNIQUE,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);

CREATE TABLE focus_nodes (
  node_id TEXT PRIMARY KEY,
  school_id TEXT NOT NULL REFERENCES focus_schools(school_id),
  name TEXT NOT NULL,
  unique_name TEXT NOT NULL UNIQUE,
  branch TEXT NOT NULL,
  tree_status TEXT NOT NULL CHECK(tree_status IN ('current', 'legacy')),
  rank_count INTEGER NOT NULL CHECK(rank_count > 0),
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL,
  mechanics_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX focus_nodes_school_branch ON focus_nodes(school_id, tree_status, branch, name);

CREATE TABLE focus_artifacts (
  artifact_id TEXT PRIMARY KEY,
  school_id TEXT NOT NULL UNIQUE REFERENCES focus_schools(school_id),
  name TEXT NOT NULL,
  strike_node_id TEXT NOT NULL UNIQUE REFERENCES focus_nodes(node_id),
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);

UPDATE game_meta SET value = '4' WHERE key = 'schema_version';
PRAGMA user_version = 4;
