import argparse, json, shutil, subprocess, tempfile
from datetime import datetime, timezone
from pathlib import Path
from common import ROOT, POLARIA, sha256, write_json
from scope_filter import filter_catalog
from ability_scaling import import_ability_scaling
from apply_weapon_overrides import apply_weapon_overrides

p=argparse.ArgumentParser(description='Fetch and normalize a new Polaria source snapshot')
p.add_argument('--snapshot',required=True,help='new snapshot directory, e.g. snapshots/20261203T120000Z')
a=p.parse_args(); dest=(ROOT/a.snapshot).resolve()
if dest.exists(): raise SystemExit(f'refusing to overwrite immutable snapshot {dest}')
if not POLARIA.exists(): raise SystemExit(f'Polaria source not found at {POLARIA}; set POLARIA_SOURCE_ROOT')
with tempfile.TemporaryDirectory(prefix='polaria-intake-') as td:
    work=Path(td)/'engine'
    engine_source=POLARIA/'rust-engine'
    def ignore_engine_files(directory, names):
        ignored=set(shutil.ignore_patterns('target','local-index.sqlite3')(directory,names))
        # The temporary engine uses a separate data directory for fresh downloads.
        if Path(directory)==engine_source:
            ignored.add('data')
        return ignored
    shutil.copytree(engine_source,work/'rust-engine',ignore=ignore_engine_files)
    # The origin endpoint can return 403 on hosted runners. The public
    # content CDN also serves the export index and its versioned assets.
    data_source=work/'rust-engine/src/data.rs'
    source_text=data_source.read_text()
    origin_index='https://origin.warframe.com/PublicExport/index_en.txt.lzma'
    cdn_index='https://content.warframe.com/PublicExport/index_en.txt.lzma'
    if origin_index in source_text:
        data_source.write_text(source_text.replace(origin_index,cdn_index))
    # Rust root_from_executable resolves data from CARGO_MANIFEST_DIR/../data.
    data=work/'data'; data.mkdir()
    (work/'rust-engine'/'data').symlink_to(data,target_is_directory=True)
    # The current engine reads the reviewed weapon modules during normalization.
    # Keep these revision-pinned inputs from the baseline before running it.
    baseline=ROOT/'snapshots/current/raw/weapon-wiki'
    if not baseline.exists(): raise SystemExit(f'missing reviewed weapon baseline: {baseline}')
    shutil.copytree(baseline,data/'weapon-wiki')
    subprocess.run(['cargo','run','--quiet','--manifest-path',str(work/'rust-engine/Cargo.toml'),'--','update-data'],cwd=work,check=True)
    # Existing app intake covers DE export + enemy modules. Wiki weapon module
    # files are copied from the coherent reviewed baseline until dedicated
    # revision-pinned fetchers are added; do not silently mix remote page dates.
    subprocess.run(['cargo','run','--quiet','--manifest-path',str(work/'rust-engine/Cargo.toml'),'--','normalize-cached'],cwd=work,check=True)
    curation=ROOT/'curation/weapon-overrides.json'
    if curation.exists():
        (dest/'overrides').mkdir(parents=True,exist_ok=True)
        shutil.copy2(curation,dest/'overrides/weapon-overrides.json')
        apply_weapon_overrides(data/'normalized'/'catalog.json',curation)
    raw=dest/'raw'; raw.mkdir(parents=True)
    shutil.copytree(data/'public-export',raw/'public-export')
    shutil.copytree(data/'enemy-wiki',raw/'enemy-wiki')
    shutil.copytree(data/'weapon-wiki',raw/'weapon-wiki')
    shutil.copytree(data/'normalized',dest/'generated')
    filter_catalog(dest/'generated',raw/'public-export'/'ExportWarframes_en.json')
    scaling=import_ability_scaling(raw,dest/'generated',dest/'generated'/'catalog.json')
    print('Wiki ability scaling coverage:',scaling['coverage'])
    retrieved=datetime.now(timezone.utc).isoformat()
    (dest/'overrides').mkdir(exist_ok=True)
    focus_metadata=ROOT/'snapshots/20261203-focus/overrides/focus-mechanics.json'
    if not focus_metadata.exists(): raise SystemExit(f'missing curated Focus metadata: {focus_metadata}')
    shutil.copy2(focus_metadata,dest/'overrides/focus-mechanics.json')
    registry=ROOT/'snapshots/20261203-focus/overrides/registry.json'
    if not registry.exists(): raise SystemExit(f'missing reviewed equipment registry: {registry}')
    shutil.copy2(registry,dest/'overrides/registry.json')
    write_json(dest/'snapshot.json',{'snapshotId':dest.name,'retrievedAt':retrieved,'intakeImplementation':'polaria-data/scripts/intake.py','inputsSha256':{str(f.relative_to(dest)):sha256(f) for f in sorted(dest.rglob('*')) if f.is_file()}})
print(dest)
