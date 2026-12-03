# SQLite artifact schema

## Game data artifact

`polaria-data.sqlite3` is immutable and app-bundled. It contains the versioned schema in [`../schemas/game-data-v2.sql`](../schemas/game-data-v2.sql), with `application_id=1347378241` and `user_version=2`.

- Domain tables hold weapons, mods, frames, abilities and frame-to-ability links, enemies, companions, companion items, Arcanes, Incarnon profiles/perks, and Riven stats. Stable source identifiers are primary keys; display-name lookups are indexed but not assumed unique.
- JSON payloads preserve the Polaria engine's normalized record shape during the reader migration. Typed columns support common filters, while `mod_compatibility` and `frame_abilities` represent relationships explicitly.
- `source_manifests` and `source_files` retain upstream URLs, revision IDs, retrieval times, byte counts, and SHA-256 hashes. Raw snapshots stay in the repository and are not copied into the SQLite file.
- `search_documents` stores one curated search projection per visible record. `search_fts` indexes its display name, aliases, and short summary; full JSON payloads and excluded categories never go into FTS.
- The game database has no saved-build or scenario tables and is opened read-only by the final app integration.

The adapter currently builds the v1 Polaria engine index in a temporary directory, then migrates its selected rows into v2. This keeps the current normalization behavior while reducing schema coupling. The next Polaria app change should replace `records_for`/`search` with typed-table readers and reconstruct the existing JSON-facing catalog response from those tables. Frame ability details can be joined through `frame_abilities`. The v2 artifact has been built and validated locally; the app's lock must continue to identify its v1 baseline until the app reader migration is complete.

## User database

`polaria-user.sqlite3` is separate and writable. Its initial schema is [`../schemas/user-data-v1.sql`](../schemas/user-data-v1.sql): `saved_builds`, `reference_scenarios`, and `damage_observations`. User migrations can proceed independently from game-data releases.

## Release build

`scripts/build.py` filters a checked-in snapshot, invokes the current engine indexer, converts the compatibility index to v2, builds/optimizes FTS, vacuums the output, and records schema version, category counts, and the final database hash in the artifact manifest. `scripts/validate.py` checks the SQLite integrity, foreign keys, schema/app IDs, required special entries, excluded categories, source manifests, and FTS integrity.
