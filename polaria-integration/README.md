# Polaria app integration patch

This separate repo cannot edit the Polaria checkout. The current local artifact is schema v2, while Polaria's checked-in reader still expects v1's generic `entities` tables. This document records the concrete app-side migration needed before pinning v2. The current `data.lock.json` remains the old v1 baseline and must not be updated to claim v2 compatibility until that reader migration lands.

## Mechanism

Use a release download pinned by version and SHA-256, driven by a checked-in lock file. This is less fragile than a submodule for binary artifacts: no recursive checkout state, no Git LFS requirement, and the app build can validate exactly what it bundles. A small setup script downloads only when a developer explicitly runs it or CI prepares a build; it must verify the lock hashes. It must not access the network at app startup. Until this repository has an accessible GitHub release, developers can build from a local `POLARIA_DATA_DIR` pointing at `artifacts/local`.

## Pin update runbook

1. Complete the app-side v2 reader migration below and validate existing app behavior.
2. Choose a validated, reviewed release (or a rollback release built from the prior snapshot).
3. Update Polaria's lock file with its exact tag/asset URL, database hash, manifest hash, schema version `2`, and indexer version `5`.
4. Run Polaria's explicit fetch/install script locally and in its packaging workflow, then verify the lock hashes.
5. Review the lock diff and bundle the downloaded file as a Tauri resource.
6. For rollback, pin a prior compatible release tag and hashes and rebuild; never retarget an existing release tag.

## Patch outline

1. Add `polaria-data.lock.json` with the selected release URL/tag, DB SHA-256, manifest SHA-256, and expected database schema/indexer versions.
2. Add a script in Polaria (for example `scripts/fetch-data-artifact.py`) that verifies local cache first, otherwise downloads the exact versioned release asset to a temp file, checks SHA-256, then atomically installs it under `rust-engine/data/release/`.
3. Add the SQLite release file as a Tauri resource. Keep a dev fallback to the verified local artifact only; fail with a clear setup command if missing.
4. At runtime, copy the bundled immutable game-data DB into app data on first run or when the bundled artifact hash changes. Open it read-only for game queries. Initialize `polaria-user.sqlite3` using this repo's `schemas/user-data-v1.sql` in the writable app-data directory for saved builds/scenarios. Do not call `sync_index` or any source-fetch code from startup.
5. Migrate `rust-engine/src/database.rs` from v1's `entities/sources/entity_search` to typed v2 tables. Map existing catalog categories to domain tables and reconstruct the current JSON response from `payload_json`; use `search_documents`/`search_fts` for search. Resolve ability catalog rows through `frame_abilities` joined to canonical `abilities`, preserving frame and slot in the returned records. Route saved-build and reference-scenario reads/writes to the writable user DB. Keep schema compatibility checks against the lock and release manifest.
6. Update CI/build instructions to run the explicit artifact fetch step before Tauri packaging. Check in the lock file and the downloaded release asset cache metadata, not a mutable branch reference.

No app source has been modified in this repository. The schema-aware read-only query split in Polaria's `rust-engine/src/database.rs`, user DB routing, and startup/resource changes in `desktop/src-tauri/src/lib.rs` remain required before this v2 artifact can be pinned by the app.
