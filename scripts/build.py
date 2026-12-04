import argparse
import json
import shutil
import tempfile
import sqlite3
from pathlib import Path
from common import ROOT, POLARIA, assemble_engine_root, engine, sha256, write_json
from scope_filter import filter_catalog, filter_index_inputs
from migrate_schema import add_focus_v4, add_warframe_stats_v5, build_v3

p=argparse.ArgumentParser(); p.add_argument('--snapshot',default='snapshots/20261203-lizzie'); p.add_argument('--output',default='artifacts/local'); p.add_argument('--artifact-version',default='0.5.0-dev'); a=p.parse_args()
snapshot=(ROOT/a.snapshot).resolve(); out=(ROOT/a.output).resolve()
if not (snapshot/'raw/public-export/manifest.json').exists(): raise SystemExit(f"missing snapshot: {snapshot}")
with tempfile.TemporaryDirectory(prefix='polaria-data-build-') as td:
    temp=Path(td); engine_copy=temp/'polaria'; shutil.copytree(POLARIA,engine_copy,ignore=shutil.ignore_patterns('target','node_modules','.git','build','.svelte-kit','.vite')); root=assemble_engine_root(snapshot,engine_copy/'rust-engine')
    engine_root=engine_copy/'rust-engine'
    # The normalized outputs are snapshot inputs. Do not normalize on build: the
    # current Polaria CLI's normalize-cached also refreshes timestamps and
    # has no versioned curation merge contract yet.
    shutil.copytree(snapshot/'generated', temp/'normalized')
    removed=filter_catalog(temp/'normalized', snapshot/'raw/public-export/ExportWarframes_en.json')
    print(f"scope filter excluded {removed} Necramech-compatible mods")
    shutil.rmtree(root/'data/normalized')
    shutil.copytree(temp/'normalized', root/'data/normalized')
    excluded=filter_index_inputs(root/'data')
    print(f"scope filter excluded indexed export records: {excluded}")
    compatibility_db=temp/'compatibility-index.sqlite3'
    engine(['db-index',str(compatibility_db)],engine_root)
    # Checkpoint WAL and close the handle before copying; Tauri ships one file.
    conn=sqlite3.connect(compatibility_db); conn.execute('PRAGMA wal_checkpoint(TRUNCATE)'); conn.close()
    db=temp/'polaria-data.sqlite3'
    database_counts=build_v3(compatibility_db,db,snapshot)
    focus_counts=add_focus_v4(db, snapshot/'raw/public-export/ExportUpgrades_en.json', snapshot/'overrides/focus-mechanics.json')
    database_counts.update(focus_counts)
    frame_counts=add_warframe_stats_v5(db, snapshot/'raw/public-export/ExportWarframes_en.json')
    database_counts.update(frame_counts)
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(db,out/'polaria-data.sqlite3')
    input_files=[]
    for path in sorted(snapshot.rglob('*')):
        if path.is_file(): input_files.append({'path':str(path.relative_to(snapshot)),'bytes':path.stat().st_size,'sha256':sha256(path)})
    manifest={'artifactVersion':a.artifact_version,'snapshotId':snapshot.name,'inputFiles':input_files,'scopeFilters':{'rule':'polaria-content-scope-v2','excludedFromIndex':excluded},'databaseCounts':database_counts,'abilityScalingCoverage':json.loads((snapshot/'generated/ability-scaling.json').read_text()).get('coverage',{}),'database':{'file':'polaria-data.sqlite3','bytes':(out/'polaria-data.sqlite3').stat().st_size,'sha256':sha256(out/'polaria-data.sqlite3')},'normalizedManifestSha256':sha256(temp/'normalized/manifest.json'),'engineSource':'Polaria rust-engine/src/database.rs plus polaria-data schema adapter','engineSchemaVersion':5,'indexerVersion':'6'}
    write_json(out/'manifest.json',manifest)
print(out)
