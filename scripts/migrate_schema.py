"""Convert the engine's compatibility index into the versioned data artifact schema."""
import json
import hashlib
import sqlite3
from pathlib import Path
from collections import Counter

SCHEMA = Path(__file__).resolve().parents[1] / 'schemas/game-data-v3.sql'

TABLES = {
    'weapon': 'weapons', 'mod': 'mods', 'warframe': 'warframes', 'ability': 'abilities',
    'enemy': 'enemies', 'companion': 'companions', 'companion_item': 'companion_items',
    'arcane': 'arcanes', 'incarnon': 'incarnon_profiles',
    'incarnon_perk': 'incarnon_perks', 'riven_stat': 'riven_stats',
}

def build_v3(source_db: Path, output_db: Path, snapshot: Path) -> dict:
    src = sqlite3.connect(f'file:{source_db.resolve()}?mode=ro', uri=True)
    src.row_factory = sqlite3.Row
    out = sqlite3.connect(output_db)
    out.execute('PRAGMA foreign_keys=ON')
    out.executescript(SCHEMA.read_text())
    out.execute('BEGIN')
    try:
        for row in src.execute('SELECT source_id,retrieved_at,manifest_sha256,manifest_json FROM sources ORDER BY source_id'):
            out.execute('INSERT INTO source_manifests VALUES(?,?,?,?)', tuple(row))
            add_source_files(out, row['source_id'], row['manifest_json'])
        old_meta = dict(src.execute('SELECT key,value FROM app_meta'))
        for key, value in {
            'schema_version': '3', 'indexer_version': '5', 'snapshot_id': snapshot.name,
            'source_fingerprint': old_meta.get('source_fingerprint', ''),
        }.items():
            out.execute('INSERT INTO game_meta VALUES(?,?)', (key, value))

        ids = {}
        for category, table in TABLES.items():
            for row in src.execute('SELECT entity_id,name,lookup_name,summary,source_id,payload_json FROM entities WHERE category=? ORDER BY entity_id', (category,)):
                entity_id, name, lookup, _, source_id, encoded = tuple(row)
                payload = json.loads(encoded)
                insert_domain_row(out, category, table, entity_id, name, lookup, source_id, payload, encoded)
                ids[(category, entity_id)] = True
                add_search_document(out, category, entity_id, name, row['summary'], source_id, payload)

        # Preserve frame/slot relationships separately from each frame's JSON-compatible payload.
        for row in src.execute("SELECT entity_id,name,source_id,payload_json FROM entities WHERE category='warframe' ORDER BY entity_id"):
            frame_id = row['entity_id']; frame = json.loads(row['payload_json'])
            for slot, ability in enumerate(frame.get('abilities', [])):
                # Keep the canonical ability key consistent with both the
                # frame relationship and searchable Public Export rows. Some
                # newly exported abilities omit abilityUniqueName; for those,
                # the indexer keys the search row as ability:<frame>:<slot>.
                aid = ability.get('abilityUniqueName') or f"{frame['name'].lower()}:{slot}"
                canonical_id = f"ability:{aid}"
                ability_json = json.dumps(ability, separators=(',', ':'), ensure_ascii=False)
                out.execute('INSERT OR IGNORE INTO abilities VALUES(?,?,?,?,?)', (
                    canonical_id, aid, ability.get('abilityName','Unknown ability'), 'public_export', ability_json
                ))
                link_id = f"ability:{frame['name'].lower()}:{slot}"
                out.execute('INSERT INTO frame_abilities VALUES(?,?,?,?)', (link_id, frame_id, slot, canonical_id))

        # Wiki ability scaling is an independently sourced, revision-pinned dataset.
        scaling_path=snapshot/'generated/ability-scaling.json'
        source_manifest_path=snapshot/'raw/ability-wiki/manifest.json'
        if scaling_path.exists() and source_manifest_path.exists():
            scaling=json.loads(scaling_path.read_text(encoding='utf-8'))
            source_manifest=json.loads(source_manifest_path.read_text(encoding='utf-8'))
            source_id=source_manifest['sourceId']
            manifest_json=json.dumps(source_manifest,separators=(',', ':'),ensure_ascii=False)
            out.execute('INSERT INTO source_manifests VALUES(?,?,?,?)',(
                source_id,source_manifest.get('retrievedAt',''),hashlib.sha256(manifest_json.encode()).hexdigest(),manifest_json
            ))
            add_source_files(out,source_id,manifest_json)
            imported=set()
            for entry in scaling.get('abilities',[]):
                payload=entry.get('wikiDefinition',{})
                for ability_id in entry.get('abilityIds',[]):
                    if not out.execute('SELECT 1 FROM abilities WHERE ability_id=?',(ability_id,)).fetchone():
                        raise ValueError(f"Wiki scaling references unknown ability id {ability_id} ({entry.get('abilityName')})")
                    if ability_id in imported:
                        raise ValueError(f"Duplicate Wiki scaling definition for {ability_id}")
                    imported.add(ability_id)
                    out.execute('INSERT INTO ability_scalings VALUES(?,?,?,?,?,?,?)',(
                        ability_id,entry['abilityName'],source_id,str(source_manifest['revisionId']),
                        json.dumps(entry.get('inputs',[]),separators=(',', ':'),ensure_ascii=False),
                        json.dumps(entry.get('outputs',[]),separators=(',', ':'),ensure_ascii=False),
                        json.dumps(payload,separators=(',', ':'),ensure_ascii=False),
                    ))

        # Index a curated projection, separate from the canonical JSON payloads.
        for row in list(out.execute('SELECT document_id,display_name,aliases,summary FROM search_documents')):
            out.execute('INSERT INTO search_fts(rowid,display_name,aliases,summary) VALUES(?,?,?,?)', tuple(row))
        out.commit()
        out.execute("INSERT INTO search_fts(search_fts) VALUES('optimize')")
        out.commit()
        out.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        out.execute('VACUUM')
        check=out.execute('PRAGMA foreign_key_check').fetchall()
        if check: raise ValueError(f'foreign-key violations: {check[:5]}')
        counts={category:out.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for category,table in TABLES.items()}
        counts['frame_abilities']=out.execute('SELECT count(*) FROM frame_abilities').fetchone()[0]
        counts['ability_scalings']=out.execute('SELECT count(*) FROM ability_scalings').fetchone()[0]
        counts['search_documents']=out.execute('SELECT count(*) FROM search_documents').fetchone()[0]
        out.close(); src.close()
        return counts
    except Exception:
        out.rollback(); out.close(); src.close()
        raise

def add_focus_v4(database: Path, public_export_path: Path, mechanics_path: Path) -> dict:
    """Add typed Focus data without polluting the searchable mod catalog."""
    exported = json.loads(public_export_path.read_text())
    upgrades = exported.get('ExportFocusUpgrades', [])
    mechanics = json.loads(mechanics_path.read_text())
    track_to_school = {
        'Attack': 'madurai', 'Tactic': 'naramon', 'Ward': 'unairu',
        'Defense': 'vazarin', 'Power': 'zenurik',
    }
    school_defs = mechanics['schools']
    node_meta = mechanics.get('nodes', {})
    legacy_nodes = {unique for definition in school_defs.values() for unique in definition.get('legacyNodes', [])}
    expected_tracks = mechanics.get('expectedSchoolNodeCounts', {})
    actual_tracks = Counter()
    school_counts = Counter()
    nodes_by_unique = {}
    for node in upgrades:
        unique_name = node.get('uniqueName', '')
        parts = unique_name.split('/')
        if len(parts) < 7 or parts[1:4] != ['Lotus', 'Upgrades', 'Focus']:
            raise ValueError(f'unrecognized Focus upgrade path: {unique_name}')
        school_id = track_to_school.get(parts[4])
        if not school_id:
            raise ValueError(f'unknown Focus school path segment: {unique_name}')
        nodes_by_unique[unique_name] = (school_id, parts[5], node)
        school_counts[school_id] += 1
        actual_tracks[parts[4]] += 1
    if len(upgrades) != mechanics.get('expectedExportNodeCount') or dict(actual_tracks) != expected_tracks:
        raise ValueError(f'Focus Public Export changed; review legacy/current node classification: {dict(actual_tracks)}')
    if set(school_counts) != set(school_defs):
        raise ValueError(f'Focus school coverage mismatch: {school_counts}')
    if len(nodes_by_unique) != len(upgrades):
        raise ValueError('duplicate Focus upgrade uniqueName in Public Export')
    missing_legacy = legacy_nodes - set(nodes_by_unique)
    if missing_legacy:
        raise ValueError(f'curated legacy Focus nodes are missing from Public Export: {sorted(missing_legacy)}')
    legacy_counts = Counter(nodes_by_unique[unique][0] for unique in legacy_nodes)
    if any(school_counts[school] - legacy_counts[school] != 15 for school in school_counts):
        raise ValueError(f'current Focus tree does not resolve to 15 nodes per school: {school_counts}, {legacy_counts}')

    db = sqlite3.connect(database)
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript((Path(__file__).resolve().parents[1] / 'schemas/migrations/004-focus-schools.sql').read_text())
    artifact_model = mechanics['artifactModel']
    for school_id, definition in school_defs.items():
        payload = {**definition, 'artifactModel': artifact_model}
        db.execute(
            'INSERT INTO focus_schools VALUES(?,?,?,?,?)',
            (school_id, definition['name'], definition['displayOrder'], 'public_export', json.dumps(payload, separators=(',', ':'), ensure_ascii=False)),
        )
    for unique_name in sorted(nodes_by_unique):
        school_id, branch, node = nodes_by_unique[unique_name]
        node_id = f'focus-node:{unique_name}'
        tree_status = 'legacy' if unique_name in legacy_nodes else 'current'
        rank_stats = node.get('levelStats') or []
        node_effect = node_meta.get(unique_name, {'effectClass': 'other_focus_upgrade'})
        payload = {**node, 'effectMetadataSource': 'wiki-curation' if unique_name in node_meta else 'public-export-only'}
        db.execute(
            'INSERT INTO focus_nodes VALUES(?,?,?,?,?,?,?,?,?,?)',
            (node_id, school_id, node.get('name', 'Unknown Focus node'), unique_name, branch, tree_status, len(rank_stats), 'public_export',
             json.dumps(payload, separators=(',', ':'), ensure_ascii=False),
             json.dumps(node_effect, separators=(',', ':'), ensure_ascii=False)),
        )
    for school_id, definition in school_defs.items():
        artifact = definition['artifact']
        unique_name = artifact['strikeNode']
        entry = nodes_by_unique.get(unique_name)
        if not entry or entry[0] != school_id:
            raise ValueError(f"Tauron artifact strike node missing or assigned to wrong school: {unique_name}")
        payload = {**artifact, **artifact_model, 'wikiUrl': definition['wikiUrl']}
        db.execute(
            'INSERT INTO focus_artifacts VALUES(?,?,?,?,?,?)',
            (f'tektolyst:{school_id}', school_id, artifact['name'], f'focus-node:{unique_name}', 'public_export',
             json.dumps(payload, separators=(',', ':'), ensure_ascii=False)),
        )
    db.commit()
    counts = {
        'focus_schools': db.execute('SELECT count(*) FROM focus_schools').fetchone()[0],
        'focus_nodes': db.execute('SELECT count(*) FROM focus_nodes').fetchone()[0],
        'focus_nodes_current': db.execute("SELECT count(*) FROM focus_nodes WHERE tree_status='current'").fetchone()[0],
        'focus_nodes_legacy': db.execute("SELECT count(*) FROM focus_nodes WHERE tree_status='legacy'").fetchone()[0],
        'focus_artifacts': db.execute('SELECT count(*) FROM focus_artifacts').fetchone()[0],
        'focus_nodes_with_curated_mechanics': db.execute("SELECT count(*) FROM focus_nodes WHERE mechanics_json != '{\"effectClass\":\"other_focus_upgrade\"}'").fetchone()[0],
    }
    fk_errors = db.execute('PRAGMA foreign_key_check').fetchall()
    if fk_errors:
        raise ValueError(f'Focus data foreign-key violations: {fk_errors[:5]}')
    db.close()
    return counts

def add_warframe_stats_v5(database: Path, public_export_path: Path) -> dict:
    """Store rank-30 Warframe stats in the same versioned catalog as abilities."""
    exported = json.loads(public_export_path.read_text(encoding='utf-8'))
    eligible_frames = [
        frame for frame in exported.get('ExportWarframes', [])
        if frame.get('productCategory') == 'Suits' and not frame.get('codexSecret', False)
    ]
    source_frames = {frame['name'].casefold(): frame for frame in eligible_frames}
    if len(source_frames) != len(eligible_frames):
        raise ValueError('duplicate Warframe names in Public Export stat records')
    db = sqlite3.connect(database)
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript((Path(__file__).resolve().parents[1] / 'schemas/migrations/005-warframe-stats.sql').read_text())
    frames = {name.casefold(): (frame_id, name) for frame_id, name in db.execute('SELECT frame_id,name FROM warframes')}
    missing = sorted(set(frames) - set(source_frames))
    extra = sorted(set(source_frames) - set(frames))
    if missing or extra:
        raise ValueError(f'Warframe stat identity mismatch: missing export records={missing}, not in catalog={extra}')
    source_id = 'public_export'
    inserted = 0
    for lookup, (frame_id, name) in frames.items():
        frame = source_frames[lookup]
        payload = {
            'health': frame.get('health') or 0,
            'shield': frame.get('shield') or 0,
            'armor': frame.get('armor') or 0,
            'energy': frame.get('power') or 0,
            'sprintSpeed': frame.get('sprintSpeed') or 0,
        }
        db.execute(
            'INSERT INTO warframe_stats VALUES(?,?,?,?,?,?,?,?)',
            (frame_id, source_id, payload['health'], payload['shield'], payload['armor'], payload['energy'],
             payload['sprintSpeed'], json.dumps(payload, separators=(',', ':'), ensure_ascii=False)),
        )
        inserted += 1
    db.commit()
    fk_errors = db.execute('PRAGMA foreign_key_check').fetchall()
    if fk_errors:
        raise ValueError(f'Warframe stat foreign-key violations: {fk_errors[:5]}')
    db.close()
    return {'warframe_stats': inserted}

def add_source_files(db, source_id, manifest_json):
    manifest=json.loads(manifest_json)
    retrieved=str(manifest.get('retrievedAt',manifest.get('retrievedAtUnix','')))
    files=manifest.get('files',{})
    rows=[]
    if isinstance(files,dict):
        for name,value in files.items():
            if not isinstance(value,dict): continue
            rows.append((source_id,value.get('file',name),value.get('url',''),str(value.get('revisionId','')),retrieved,int(value.get('bytes',0)),value.get('sha256','')))
    elif isinstance(files,list):
        for value in files:
            if not isinstance(value,dict): continue
            rows.append((source_id,value.get('path',''),value.get('url',''),str(value.get('revisionId','')),retrieved,int(value.get('bytes',0)),value.get('sha256','')))
    for row in rows:
        if row[1] and row[6]: db.execute('INSERT OR IGNORE INTO source_files VALUES(?,?,?,?,?,?,?)',row)
    index=manifest.get('index')
    if isinstance(index,dict) and index.get('sha256'):
        db.execute('INSERT OR IGNORE INTO source_files VALUES(?,?,?,?,?,?,?)',(
            source_id,'index_en.txt.lzma',manifest.get('indexUrl',''), '', retrieved,
            int(index.get('bytes',0)),index['sha256']))

def insert_domain_row(db, category, table, entity_id, name, lookup, source_id, payload, encoded):
    base=(entity_id,name,lookup,source_id,encoded)
    if category=='weapon':
        db.execute('INSERT INTO weapons(weapon_id,name,lookup_name,slot,weapon_category,source_id,payload_json) VALUES(?,?,?,?,?,?,?)',
                   (entity_id,name,lookup,payload.get('slot'),payload.get('category') or '',source_id,encoded))
    elif category=='mod':
        db.execute('INSERT INTO mods(mod_id,name,lookup_name,mod_type,codex_secret,source_id,payload_json) VALUES(?,?,?,?,?,?,?)',
                   (entity_id,name,lookup,payload.get('type') or '',int(bool(payload.get('codexSecret'))),source_id,encoded))
        compat=payload.get('compatibility')
        if compat: db.execute('INSERT INTO mod_compatibility VALUES(?,?)',(entity_id,str(compat)))
    elif category=='warframe':
        db.execute('INSERT INTO warframes(frame_id,name,lookup_name,source_id,payload_json) VALUES(?,?,?,?,?)',base)
    elif category=='ability':
        # Canonical abilities and frame links are populated from Warframe payloads below.
        pass
    elif category=='enemy':
        db.execute('INSERT INTO enemies(enemy_id,name,lookup_name,faction,base_health,base_shields,base_armor,base_overguard,base_level,source_id,payload_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                   (entity_id,name,lookup,payload.get('faction') or '',float(payload.get('baseHealth') or 0),float(payload.get('baseShields') or 0),float(payload.get('baseArmor') or 0),float(payload.get('baseOverguard') or 0),float(payload.get('baseLevel') or 1),source_id,encoded))
    elif category=='companion':
        db.execute('INSERT INTO companions VALUES(?,?,?,?,?)',base)
    elif category=='companion_item':
        db.execute('INSERT INTO companion_items VALUES(?,?,?,?,?)',base)
    elif category=='arcane':
        db.execute('INSERT INTO arcanes VALUES(?,?,?,?,?)',base)
    elif category=='incarnon':
        db.execute('INSERT INTO incarnon_profiles VALUES(?,?,?,?,?)',base)
    elif category=='incarnon_perk':
        suffix=entity_id.removeprefix('incarnon-perk:')
        matches=[(r[0],r[1]) for r in db.execute('SELECT profile_id,lookup_name FROM incarnon_profiles') if suffix.startswith(r[1]+':')]
        if not matches:
            raise ValueError(f'no Incarnon profile owns perk {entity_id}')
        profile_id=max(matches,key=lambda pair:len(pair[1]))[0]
        db.execute('INSERT INTO incarnon_perks(perk_id,profile_id,name,source_id,payload_json) VALUES(?,?,?,?,?)',(entity_id,profile_id,name,source_id,encoded))
    elif category=='riven_stat':
        db.execute('INSERT INTO riven_stats VALUES(?,?,?,?,?)',base)

def add_search_document(db, category, entity_id, name, old_summary, source_id, payload):
    if category=='ability' and payload.get('abilityUniqueName'):
        entity_id=f"ability:{payload['abilityUniqueName']}"
    aliases=[]
    for key in ('lookupName','uniqueName','family','slot','weaponClass','compatibility','weaponName','category'):
        value=payload.get(key)
        if isinstance(value,str) and value and value.casefold()!=name.casefold(): aliases.append(value)
    description=payload.get('description')
    if isinstance(description,str): aliases.append(description)
    elif isinstance(description,list): aliases.extend(str(x) for x in description if isinstance(x,str))
    db.execute('INSERT OR IGNORE INTO search_documents(entity_type,entity_id,display_name,aliases,summary,source_id) VALUES(?,?,?,?,?,?)',
               (category,entity_id,name,' '.join(dict.fromkeys(aliases)),old_summary,source_id))
