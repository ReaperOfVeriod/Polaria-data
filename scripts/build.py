import argparse
import json
import shutil
import tempfile
import sqlite3
from pathlib import Path
from common import ROOT, POLARIA, assemble_engine_root, engine, sha256, write_json
from scope_filter import filter_catalog, filter_index_inputs

p=argparse.ArgumentParser(); p.add_argument('--snapshot',default='snapshots/current'); p.add_argument('--output',default='artifacts/local'); a=p.parse_args()
snapshot=(ROOT/a.snapshot).resolve(); out=(ROOT/a.output).resolve()
if not (snapshot/'raw/public-export/manifest.json').exists(): raise SystemExit(f"missing snapshot: {snapshot}")
with tempfile.TemporaryDirectory(prefix='polaria-data-build-') as td:
    temp=Path(td); engine_copy=temp/'polaria'; shutil.copytree(POLARIA,engine_copy,ignore=shutil.ignore_patterns('target','node_modules','.git','build','.svelte-kit','.vite')); root=assemble_engine_root(snapshot,engine_copy/'rust-engine')
    engine_root=engine_copy/'rust-engine'
    # The normalized outputs are snapshot inputs. Do not normalize on build: the
    # current Polaria CLI's normalize-cached also refreshes timestamps and
    # has no versioned curation merge contract yet.
    shutil.copytree(snapshot/'generated', temp/'normalized')
    removed=filter_catalog(temp/'normalized')
    print(f"scope filter excluded {removed} Necramech-compatible mods")
    shutil.rmtree(root/'data/normalized')
    shutil.copytree(temp/'normalized', root/'data/normalized')
    excluded=filter_index_inputs(root/'data')
    print(f"scope filter excluded indexed export records: {excluded}")
    db=temp/'polaria-data.sqlite3'
    engine(['db-index',str(db)],engine_root)
    # Checkpoint WAL and close the handle before copying; Tauri ships one file.
    conn=sqlite3.connect(db); conn.execute('PRAGMA wal_checkpoint(TRUNCATE)'); conn.close()
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(db,out/'polaria-data.sqlite3')
    shutil.copytree(temp/'normalized',out/'normalized')
    input_files=[]
    for path in sorted(snapshot.rglob('*')):
        if path.is_file(): input_files.append({'path':str(path.relative_to(snapshot)),'bytes':path.stat().st_size,'sha256':sha256(path)})
    manifest={'artifactVersion':'0.1.0','snapshotId':snapshot.name,'inputFiles':input_files,'scopeFilters':{'rule':'polaria-content-scope-v2','excludedFromIndex':excluded},'database':{'file':'polaria-data.sqlite3','bytes':(out/'polaria-data.sqlite3').stat().st_size,'sha256':sha256(out/'polaria-data.sqlite3')},'normalizedManifestSha256':sha256(out/'normalized/manifest.json'),'engineSource':'Polaria rust-engine/src/database.rs','engineSchemaVersion':1,'indexerVersion':'4'}
    write_json(out/'manifest.json',manifest)
print(out)
