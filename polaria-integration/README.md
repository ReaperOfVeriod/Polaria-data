# Polaria app integration

This repository owns the source snapshots and reproducible game-data artifact. Polaria's Rust reader now supports the v2 typed schema while retaining v1 compatibility. The desktop opens game data read-only and keeps saved builds and other user records in `polaria-user.sqlite3`. The v2 data release `v0.2.0` is published privately and pinned in this repository's `data.lock.json`. Polaria also pins it in `polaria-data.lock.json`, downloads it explicitly through the authenticated GitHub CLI, verifies both artifact hashes and schema metadata, and bundles the database for Tauri builds.

## Local development

Build and validate a local artifact with the commands in the repository README. Point Polaria at it using either:

```sh
POLARIA_DATA_DB=/path/to/Polaria-data/artifacts/local/polaria-data.sqlite3
# or
POLARIA_DATA_DIR=/path/to/Polaria-data
```

The app opens that file read-only. It does not intake, rebuild, or fetch data at startup. Existing user tables are migrated idempotently from the previous combined Polaria database; the original file is left intact.

## Pin and package a release

After the source and redistribution review is complete:

1. Select and review a validated snapshot/release. Keep public release publishing disabled until licensing and revision-pinned Wiki intake are resolved.
2. Add `polaria-data.lock.json` to Polaria with the immutable tag, database and manifest SHA-256 values, and expected schema/indexer versions.
3. Add an explicit Polaria setup/build step that downloads that exact release asset to a temporary file, verifies its hashes, and atomically installs it. For private releases, CI needs a narrowly scoped credential; the running desktop must never fetch data.
4. Bundle the verified SQLite release as a Tauri resource and run the setup step before packaging. Preserve the local development overrides above.
5. Add release-manifest compatibility checks against the app's expected schema and indexer versions. Do not pin a mutable branch or `latest` URL.

The app-side v2 reader, separate user DB routing, immutable release pin, verified downloader, and Tauri resource mapping are implemented in Polaria. Public distribution remains disabled pending source and licensing review.
