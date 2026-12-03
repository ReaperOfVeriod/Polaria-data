# Incarnon data snapshot

`incarnon-profiles.json` is generated from the public WARFRAME Wiki weapon modules and weapon evolution pages saved under `sources/`. `manifest.json` pins SHA-256 hashes for each source and the generated catalog, records coverage counts, URLs, and known data limitations.

Coverage includes Genesis adapters and naturally Incarnon weapons represented in the source snapshot. It includes weapon variants (for example Prime and non-Prime) where the module supplies a corresponding weapon variant. Not every variant has a distinct transformed-mode record; inspect `profilesWithFormModes` in the manifest. Evolution descriptions are retained even where the current simulator does not translate their mechanics into numeric effects. The effect parser is heuristic and requires per-perk verification before treating a result as game-accurate.

To refresh, retrieve a coherent new snapshot of the Wiki weapon modules and article source pages, regenerate `incarnon-profiles.json`, then recompute `manifest.json`. Do not mix dates or module/article snapshots silently. Updating Public Export with `cargo run --manifest-path rust-engine/Cargo.toml -- update-data` does not refresh these Wiki files.
