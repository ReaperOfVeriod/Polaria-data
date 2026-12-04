# Polaria app integration

This repository owns the source snapshots and reproducible game-data artifact. Polaria's Rust reader supports the v5 typed schema while retaining compatibility with older artifacts. The desktop opens game data read-only and keeps saved builds and other user records in `polaria-user.sqlite3`. The latest data release `v0.5.0` (schema v5, indexer v6) is pinned in this repository's `data.lock.json` and in Polaria's `polaria-data.lock.json`; the app verifies both artifact hashes and schema metadata, then bundles the database for Tauri builds.

## Local development

Build and validate a local artifact with the commands in the repository README. Point Polaria at it using either:

```sh
POLARIA_DATA_DB=/path/to/Polaria-data/artifacts/local/polaria-data.sqlite3
# or
POLARIA_DATA_DIR=/path/to/Polaria-data
```

The app opens that file read-only. It does not intake, rebuild, or fetch data at startup. Existing user tables are migrated idempotently from the previous combined Polaria database; the original file is left intact.

## Pin and package a release

For a future release:

1. Select and review a validated snapshot/release, including source provenance and data scope.
2. Add `polaria-data.lock.json` to Polaria with the immutable tag, database and manifest SHA-256 values, and expected schema/indexer versions.
3. Add an explicit Polaria setup/build step that downloads that exact release asset to a temporary file, verifies its hashes, and atomically installs it. The running desktop must never fetch data.
4. Bundle the verified SQLite release as a Tauri resource and run the setup step before packaging. Preserve the local development overrides above.
5. Add release-manifest compatibility checks against the app's expected schema and indexer versions. Do not pin a mutable branch or `latest` URL.

The app-side v5 reader, separate user DB routing, immutable release pin, verified downloader, and Tauri resource mapping are implemented in Polaria.
