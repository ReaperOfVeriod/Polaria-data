# Polaria app integration patch

This separate repo cannot edit the Polaria checkout. The following is the proposed app-side contract to apply there when this data repo has a reviewed GitHub release. The starter `data.lock.json` in the Polaria checkout points to the immutable release/tag plus artifact and manifest hashes. Current baseline hashes are recorded there once generated.

## Mechanism

Use a release download pinned by version and SHA-256, driven by a checked-in lock file. This is less fragile than a submodule for binary artifacts: no recursive checkout state, no Git LFS requirement, and the app build can validate exactly what it bundles. A small setup script downloads only when a developer explicitly runs it or CI prepares a build; it must verify the lock hashes. It must not access the network at app startup. Until this repository has an accessible GitHub release, developers can build from a local `POLARIA_DATA_DIR` pointing at `artifacts/local`.

## Pin update runbook

1. Choose a validated release (or a rollback release built from the prior snapshot).
2. Copy its `manifest.json` and `polaria-data.sqlite3` SHA-256 values into Polaria's lock file. Record the exact tag and immutable release asset URL.
3. Run Polaria's explicit fetch/install script locally and in its packaging workflow, then verify the lock hashes.
4. Review the lock diff and bundle the downloaded file as a Tauri resource.
5. For rollback, pin the previous release tag and hashes and rebuild; never retarget an existing release tag.

## Patch outline

1. Add `polaria-data.lock.json` with the selected release URL/tag, DB SHA-256, manifest SHA-256, and expected DB schema/indexer versions.
2. Add a script in Polaria (for example `scripts/fetch-data-artifact.py`) that verifies local cache first, otherwise downloads the exact versioned release asset to a temp file, checks SHA-256, then atomically installs it under `rust-engine/data/release/`.
3. Add the SQLite release file as a Tauri resource. Keep a dev fallback to the verified local artifact only; fail with a clear setup command if missing.
4. At runtime, copy the bundled immutable game-data DB into app data on first run or when the bundled artifact hash changes. Open it read-only for game queries. Keep saved loadouts/scenarios in a separate writable app-data DB. Do not call `sync_index` or any source-fetch code from startup.
5. To preserve the existing Polaria API, modify DB functions to use attached/read-only `game_data.entities/sources/entity_search` for queries and the writable DB for saved builds/reference records. Keep schema compatibility checks against the release manifest.
6. Update CI/build instructions to run the explicit artifact fetch step before Tauri packaging. Check in the lock file and the downloaded release asset cache metadata, not a mutable branch reference.

No app source has been modified in this repository. A tested executable patch still needs the schema-aware read-only query split in Polaria's `rust-engine/src/database.rs` and startup changes in `desktop/src-tauri/src/lib.rs`; both are listed as remaining work rather than silently pretending the current app can consume the artifact directly.
