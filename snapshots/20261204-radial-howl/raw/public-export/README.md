# Local Public Export snapshot

Fetched from Digital Extremes' public WARFRAME export endpoint with `cargo run --manifest-path rust-engine/Cargo.toml -- update-data`. The origin index is the version authority; each manifest filename includes the upstream content hash, and our local `manifest.json` adds retrieval time, byte counts, and SHA-256 checksums. `ExportManifest.json` maps mod `uniqueName` values to Public Export artwork paths; normalized mod records retain the corresponding CDN URL for the desktop card view.

This is raw game-derived data for local development. It is not a damage formula or simulator, and it may omit internal behavior. Check Digital Extremes' applicable terms before redistributing any of it.
