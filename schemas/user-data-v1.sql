PRAGMA application_id = 1347378241;
PRAGMA user_version = 1;
PRAGMA foreign_keys = ON;

CREATE TABLE user_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE saved_builds(
  build_id TEXT PRIMARY KEY, name TEXT NOT NULL, loadout_json TEXT NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE reference_scenarios(
  scenario_id TEXT PRIMARY KEY, name TEXT NOT NULL, game_version TEXT,
  conditions_json TEXT NOT NULL, expected_json TEXT, evidence TEXT NOT NULL DEFAULT '',
  verification_status TEXT NOT NULL DEFAULT 'unverified', updated_at TEXT NOT NULL
);
CREATE TABLE damage_observations(
  observation_id TEXT PRIMARY KEY, scenario_id TEXT, observed_json TEXT NOT NULL,
  evidence TEXT NOT NULL DEFAULT '', observed_at TEXT NOT NULL,
  FOREIGN KEY(scenario_id) REFERENCES reference_scenarios(scenario_id)
);
