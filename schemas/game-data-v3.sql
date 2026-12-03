PRAGMA application_id = 1347378241;
PRAGMA user_version = 3;
PRAGMA foreign_keys = ON;

CREATE TABLE game_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE source_manifests (
  source_id TEXT PRIMARY KEY,
  retrieved_at TEXT NOT NULL DEFAULT '',
  manifest_sha256 TEXT NOT NULL,
  manifest_json TEXT NOT NULL
);

CREATE TABLE source_files (
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  relative_path TEXT NOT NULL,
  source_url TEXT NOT NULL DEFAULT '',
  revision_id TEXT NOT NULL DEFAULT '',
  retrieved_at TEXT NOT NULL DEFAULT '',
  byte_count INTEGER NOT NULL DEFAULT 0,
  sha256 TEXT NOT NULL,
  PRIMARY KEY(source_id, relative_path)
);

CREATE TABLE weapons (
  weapon_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  slot INTEGER,
  weapon_category TEXT NOT NULL DEFAULT '',
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX weapons_lookup_name ON weapons(lookup_name);
CREATE INDEX weapons_slot_name ON weapons(slot, lookup_name);

CREATE TABLE mods (
  mod_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  mod_type TEXT NOT NULL DEFAULT '',
  codex_secret INTEGER NOT NULL DEFAULT 0 CHECK(codex_secret IN (0,1)),
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX mods_lookup_name ON mods(lookup_name);
CREATE TABLE mod_compatibility (
  mod_id TEXT NOT NULL REFERENCES mods(mod_id) ON DELETE CASCADE,
  compatibility TEXT NOT NULL,
  PRIMARY KEY(mod_id, compatibility)
);
CREATE INDEX mod_compatibility_name ON mod_compatibility(compatibility, mod_id);

CREATE TABLE warframes (
  frame_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX warframes_lookup_name ON warframes(lookup_name);

CREATE TABLE abilities (
  ability_id TEXT PRIMARY KEY,
  ability_unique_name TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX abilities_unique_name ON abilities(ability_unique_name);
CREATE TABLE frame_abilities (
  frame_ability_id TEXT PRIMARY KEY,
  frame_id TEXT NOT NULL REFERENCES warframes(frame_id) ON DELETE CASCADE,
  slot_index INTEGER NOT NULL,
  ability_id TEXT NOT NULL REFERENCES abilities(ability_id),
  UNIQUE(frame_id, slot_index)
);
CREATE INDEX frame_abilities_ability ON frame_abilities(ability_id);

CREATE TABLE ability_scalings (
  ability_id TEXT PRIMARY KEY REFERENCES abilities(ability_id) ON DELETE CASCADE,
  wiki_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  wiki_revision_id TEXT NOT NULL,
  inputs_json TEXT NOT NULL,
  outputs_json TEXT NOT NULL,
  payload_json TEXT NOT NULL
);
CREATE INDEX ability_scalings_wiki_name ON ability_scalings(wiki_name);

CREATE TABLE enemies (
  enemy_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  faction TEXT NOT NULL DEFAULT '',
  base_health REAL NOT NULL DEFAULT 0,
  base_shields REAL NOT NULL DEFAULT 0,
  base_armor REAL NOT NULL DEFAULT 0,
  base_overguard REAL NOT NULL DEFAULT 0,
  base_level REAL NOT NULL DEFAULT 1,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX enemies_lookup_name ON enemies(lookup_name);
CREATE INDEX enemies_faction_name ON enemies(faction, lookup_name);

CREATE TABLE companions (
  companion_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX companions_lookup_name ON companions(lookup_name);
CREATE TABLE companion_items (
  companion_item_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX companion_items_lookup_name ON companion_items(lookup_name);

CREATE TABLE arcanes (
  arcane_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX arcanes_lookup_name ON arcanes(lookup_name);

CREATE TABLE incarnon_profiles (
  profile_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX incarnon_profiles_lookup_name ON incarnon_profiles(lookup_name);
CREATE TABLE incarnon_perks (
  perk_id TEXT PRIMARY KEY,
  profile_id TEXT NOT NULL REFERENCES incarnon_profiles(profile_id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);
CREATE INDEX incarnon_perks_profile ON incarnon_perks(profile_id, name);

CREATE TABLE riven_stats (
  riven_stat_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  lookup_name TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  payload_json TEXT NOT NULL
);

-- Search is a deliberately small projection; never copy full payload JSON into FTS.
CREATE TABLE search_documents (
  document_id INTEGER PRIMARY KEY,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  display_name TEXT NOT NULL,
  aliases TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  source_id TEXT NOT NULL REFERENCES source_manifests(source_id),
  UNIQUE(entity_type, entity_id)
);
CREATE INDEX search_documents_type_name ON search_documents(entity_type, display_name);
CREATE VIRTUAL TABLE search_fts USING fts5(
  display_name, aliases, summary,
  content='search_documents', content_rowid='document_id',
  tokenize='unicode61 remove_diacritics 2', detail=none, columnsize=0
);
