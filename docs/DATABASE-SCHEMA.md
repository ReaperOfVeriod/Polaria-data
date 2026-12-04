# SQLite artifact schema

## Game data artifact

`polaria-data.sqlite3` is immutable and app-bundled. The latest published `v0.5.0` artifact uses schema v5 and indexer v6. Builds start from [`../schemas/game-data-v3.sql`](../schemas/game-data-v3.sql) and apply [`../schemas/migrations/004-focus-schools.sql`](../schemas/migrations/004-focus-schools.sql) and [`../schemas/migrations/005-warframe-stats.sql`](../schemas/migrations/005-warframe-stats.sql), with `application_id=1347378241` and `user_version=5`.

- Domain tables hold weapons, mods, frames, abilities and frame-to-ability links, enemies, companions, companion items, Arcanes, Incarnon profiles/perks, and Riven stats. Stable source identifiers are primary keys; display-name lookups are indexed but not assumed unique.
- JSON payloads preserve the Polaria engine's normalized record shape during the reader migration. Typed columns support common filters, while `mod_compatibility` and `frame_abilities` represent relationships explicitly.
- `source_manifests` and `source_files` retain upstream URLs, revision IDs, retrieval times, byte counts, and SHA-256 hashes. Raw snapshots stay in the repository and are not copied into the SQLite file.
- Schema v3 adds `ability_scalings`, keyed to canonical ability IDs. It stores Wiki input controls, output formulas, the original parsed definition, and the exact `Module:Maximization/data` revision used. Formulas remain source expressions; runtime evaluation and UI presentation belong to the app.
- Schema v4 adds `focus_schools`, `focus_nodes`, and `focus_artifacts`: all 105 DE Public Export Focus upgrade records, classified as 75 current-tree nodes and 30 legacy nodes, plus the five school-specific Tauron/Tektolyst artifacts. Node payloads preserve DE's per-rank text. `mechanics_json` separately records curated Wiki mechanics such as actor scope, trigger, duration source, damage layer, target conditions, and scenario inputs. Focus nodes stay out of mod search.
- Schema v5 adds `warframe_stats`, keyed to the canonical Warframe row and sourced from the same Public Export snapshot. Rank-30 Health, Shields, Armor, Energy, and Sprint Speed now travel with the corresponding frame abilities and Wiki scaling data; missing or extra frame identities fail the build instead of silently mixing snapshots.
- `search_documents` stores one curated search projection per visible record. `search_fts` indexes its display name, aliases, and short summary; full JSON payloads and excluded categories never go into FTS.
- The game database has no saved-build or scenario tables and is opened read-only by the final app integration.

The adapter currently builds the v1 Polaria engine index in a temporary directory, then migrates its selected rows into the versioned schema. This keeps normalization behavior while reducing schema coupling. Frame ability details can be joined through `frame_abilities`, with per-ability Wiki formula definitions in `ability_scalings`; Focus configuration is loaded from v4 tables, and base frame stats come from `warframe_stats` in v5.

## User database

`polaria-user.sqlite3` is separate and writable. Its initial schema is [`../schemas/user-data-v1.sql`](../schemas/user-data-v1.sql): `saved_builds`, `reference_scenarios`, and `damage_observations`. User migrations can proceed independently from game-data releases.

## Release build

`scripts/build.py` filters a checked-in snapshot, invokes the current engine indexer, converts the compatibility index to schema v3, applies Focus schema v4 and Warframe-stats schema v5, builds/optimizes FTS, vacuums the output, and records schema version, category counts, ability-scaling coverage, and the final database hash in the artifact manifest. `scripts/validate.py` checks SQLite integrity, foreign keys, schema/app IDs, Focus tree coverage, complete Warframe stat coverage, required special entries, excluded categories, source manifests, and FTS integrity.
