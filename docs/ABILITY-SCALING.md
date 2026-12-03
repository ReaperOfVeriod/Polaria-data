# Ability scaling data

Development intake fetches `Module:Maximization/data` from the WARFRAME Wiki using its MediaWiki XML export. The exact export and revision metadata are retained under each snapshot's `raw/ability-wiki/`; normalized entries are written to `generated/ability-scaling.json` and the ability-only gap report to `generated/ability-scaling-coverage.json`.

The current candidate snapshot, `20261203T120000Z`, contains Wiki revision `2825963` from 2026-11-28. The Public Export catalog has 264 unique ability names across its frame ability slots. All 264 names have a Wiki definition with at least one output in this revision; `missingWikiDefinitions` and `definitionsWithoutOutputs` are both empty. The comparison is by ability name and output presence, not a claim that every formula has been independently tested in-game.

The Wiki's `ins` and `outs` are retained as source definitions. Output expressions use the Wiki's stack-based formula syntax (for example, Null Star's `DUR 12 %of floor` particle count); Polaria's runtime must interpret these expressions using the selected build's Strength, Duration, Range, Efficiency, ability cost, and input toggles. The data importer does not evaluate formulas or infer mechanics.

Schema v3 stores each definition in `ability_scalings`, linked to canonical ability IDs and the Wiki source revision. Missing entries remain an explicit list in the coverage report so future snapshots can identify coverage regressions or new abilities without including unrelated Wiki data in the gap list.
