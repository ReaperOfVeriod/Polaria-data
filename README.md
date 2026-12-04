# Polaria game data

This repository owns versioned source snapshots and reproducible, app-ready Polaria game-data artifacts. `development` is the intake/review branch; `main` contains only data releases promoted after review. The desktop app must pin a release tag and artifact SHA-256, never a branch or `latest` URL.

## Layout

```text
snapshots/<snapshot-id>/
  raw/                 DE Public Export, enemy modules and Wiki weapon sources
                       plus the Wiki Maximization ability module
  generated/           normalized catalogs, ability formulas, coverage, provenance
  overrides/           reviewed curation for gaps in upstream export
curation/              durable reviewed overrides reapplied to new snapshots
artifacts/<release-id>/
  polaria-data.sqlite3 searchable/indexed game data
  manifest.json        snapshot identity, input/output hashes and counts
polaria-integration/   app-side artifact pin/build integration notes
scripts/               intake, build, validation, release packaging
.github/workflows/     development intake and release workflow
```

Raw snapshots are immutable once reviewed. A new intake writes a new timestamped snapshot directory; it never replaces the pinned one. Generated outputs are deterministic except for source retrieval times, recorded separately from content hashes. The published `v0.2.0` game artifact uses schema v2/indexer v5. Development snapshots build schema v4: schema v3 adds revision-pinned, ability-specific Wiki scaling definitions, and the additive v4 migration adds structured Focus schools, nodes, artifacts, and curated mechanics metadata. Focus upgrades remain separate from the searchable mod collection. User-owned records belong in the separate writable schema in [`schemas/user-data-v1.sql`](schemas/user-data-v1.sql).

The first v2 release is published privately as `v0.2.0` from the reviewed `current` snapshot. Its database and manifest hashes are recorded in [`data.lock.json`](data.lock.json). Polaria pins and verifies this release, reads the v2 artifact read-only, and bundles it for Tauri builds; user-owned records stay in a separate writable database. Do not treat a mutable branch artifact as a shipped release.

## Local use

Python 3.11+ and the Polaria Rust toolchain/dependencies are required. Install the Lua sandbox dependency before intake; build and validation need no additional Python package. Run from this repository:

```sh
python3 -m pip install -r scripts/requirements-data-intake.txt
python3 scripts/intake.py --snapshot snapshots/$(date -u +%Y%m%dT%H%M%SZ)
python3 scripts/build.py --snapshot snapshots/20261203-lizzie --output artifacts/local
python3 scripts/validate.py artifacts/local
```

Intake requires network access. Build and validation use only checked-in snapshots and the Polaria engine source at `../warframe-damage-lab` by default; override with `POLARIA_SOURCE_ROOT=/path/to/Polaria`. A pinned artifact can therefore be used offline after checkout/download. To build this imported baseline snapshot, first copy it to `snapshots/current` (already populated in the initial local repository).

The engine owns normalization and compatibility indexing. `scripts/build.py` runs its current indexer over a temporary copy of the engine source, then migrates the result into the typed schema in [`schemas/game-data-v3.sql`](schemas/game-data-v3.sql) and applies Focus v4. It never contacts upstream. The adapter preserves normalized JSON payloads for existing engine consumers and builds search text from selected fields rather than flattening every payload string. `scripts/intake.py` fetches the Wiki's `Module:Maximization/data` through `Special:Export`, stores the immutable XML export and revision metadata, normalizes its Lua table into ability inputs and output formulas, then carries forward reviewed curation. The resulting `ability_scalings` rows retain the source revision and raw definitions; the ability coverage file records the current ability-only coverage and explicit missing lists. Focus nodes retain DE Public Export rank text and pair it with explicit Wiki-derived triggers, actors, timers, damage layers, target conditions, and scenario inputs. Reviewed weapon records in `curation/weapon-overrides.json` fill Public Export gaps and are copied into each intake snapshot before catalog generation; `scripts/apply_weapon_overrides.py` validates identities and mode damage totals and updates generated catalog hashes.

## CI intake and release

The scheduled/manual workflow runs on `development`, runs the candidate intake, builds locally, validates counts/references/special cases and uploads a review artifact. CI opens a pull request against `development` with a new immutable snapshot and generated outputs. A reviewer checks the snapshot diff and provenance before merging. A reviewed snapshot is promoted by running the Release workflow on `main` against its snapshot ID; it packages the SQLite DB and manifest and creates a versioned GitHub Release. Since both repositories are private, configure a `POLARIA_READ_TOKEN` Actions secret in this repository using a fine-grained token with read-only Contents access to Polaria; both workflows require it for the cross-repo checkout. The repository is private; only run the Release workflow after review, and keep public release publishing disabled pending licensing review and completion of revision-pinned Wiki intake.

Never fast-forward `development` snapshots directly into a release without review. Promotion is reversible: select the prior snapshot/release ID, rebuild it, and create a rollback release with a new version while retaining old immutable tags.

## Promote/update the Polaria pin

See [Polaria integration](polaria-integration/README.md). Polaria's reader now supports v2 and opens the game artifact read-only, with user records separated into a writable database. Pin an approved release version and SHA-256 in Polaria, download that immutable artifact during explicit developer setup or CI packaging, verify it, and bundle it as a Tauri resource. Normal startup does not fetch or refresh game data. This standalone repo does not modify the Polaria app checkout.

## Curation and scope

Reviewed overrides should preserve the evidence URL, retrieval time, source revision/page, author/reviewer, and rationale. Include frame-to-equipment mappings, exalted and pseudo-exalted weapon types, special companions (including Venari), mod compatibility, and verified base stats when supported by evidence. Necramechs are excluded as player equipment, but enemy Necramech units remain available as simulation targets. Changes here are data only; damage formulas and UI behavior stay with the application repository.

Lizzie is curated from the Wiki's [Temple ability page](https://wiki.warframe.com/w/Temple/Abilities), [Lizzie page](https://wiki.warframe.com/w/Lizzie), and [Exalted Weapon page](https://wiki.warframe.com/w/Exalted_Weapons), because DE Public Export has no Lizzie weapon record. Its catalog entry preserves the primary Heat beam and four sonic sigil attack profiles, including mode-specific damage, crit/status values, beam radius, punch-through, forced status types, ammo cost, and Exalted Solo rank coefficients. Temple's equipment registry links Lizzie to its owner frame. The app can select each mode, reads the Rifle mod family from the data record, applies the selected frame-rank coefficient with Ability Strength as an additive base-damage contribution, and simulates supported forced statuses. Backbeat ammo generation/spending and its three extra timed forced effects are not simulated; Impact crowd control is also outside the status model.

The explicit scope filter removes relic records, Railjack weapons, Railjack avionics, mod-set records, Star Chart regions, duplicate raw Warframe export entries, and shared ability export entries from the searchable SQLite build. It also removes Necramech-compatible mods, the player-side Voidrig/Bonewidow exports and abilities, and Necramech-only weapons Arquebex and Ironbride. Playable codex-secret variants Excalibur Umbra and Excalibur Prime are explicitly retained with their own abilities and base stats. Arcanes, normalized frame abilities, Necramech enemy records, and general Archguns such as Mausolon, Morgha, and Cortege remain. Exact upstream files remain unchanged under `raw/`; the artifact manifest records the filter and excluded counts so the app-facing selection can be rebuilt and audited.

## Licensing review before public publication

See [LEGAL.md](LEGAL.md) for the project's data notice, processing summary, and source references. Pipeline code and game-derived contents are separate questions. The WARFRAME Wiki licensing page describes code contributions under CC BY-SA 3.0 unless otherwise stated and its footer/site terms identify CC BY-NC-SA 3.0 for site content. Review the current Wiki and Digital Extremes terms for each source and intended use; this repository does not make a legal determination.
