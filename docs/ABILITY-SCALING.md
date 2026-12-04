# Ability scaling data

Development intake fetches `Module:Maximization/data` from the WARFRAME Wiki using its MediaWiki XML export. The exact export and revision metadata are retained under each snapshot's `raw/ability-wiki/`; normalized entries are written to `generated/ability-scaling.json` and the ability-only gap report to `generated/ability-scaling-coverage.json`.

The current candidate snapshot, `20261204-radial-howl`, contains Wiki revision `2825963` from 2026-11-28. Intake compares against every `Suits` record in the raw Public Export, including playable `codexSecret` variants that are added to the app catalog separately. This captures variant-only abilities such as Excalibur Umbra's Radial Howl. The snapshot contains 265 unique ability names; each has a Wiki definition with at least one output, and both `missingWikiDefinitions` and `definitionsWithoutOutputs` are empty. This measures source coverage, not independent in-game verification of every formula.

The Wiki's `ins` and `outs` are retained as source definitions. Output expressions use the Wiki's stack-based formula syntax (for example, Null Star's `DUR 12 %of floor` particle count); Polaria's runtime must interpret these expressions using the selected build's Strength, Duration, Range, Efficiency, ability cost, and input toggles. The data importer does not evaluate formulas or infer mechanics.

Schema v3 stores each definition in `ability_scalings`, linked to canonical ability IDs and the Wiki source revision. Missing entries remain an explicit list in the coverage report so future snapshots can identify coverage regressions or new abilities without including unrelated Wiki data in the gap list.
