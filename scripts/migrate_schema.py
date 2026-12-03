"""Convert the engine's compatibility index into the versioned data artifact schema."""
import json
import hashlib
import sqlite3
from pathlib import Path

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
                aid = ability.get('abilityUniqueName') or f"{frame_id}:ability:{slot}"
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
    aliases=[]
    for key in ('lookupName','uniqueName','family','slot','weaponClass','compatibility','weaponName','category'):
        value=payload.get(key)
        if isinstance(value,str) and value and value.casefold()!=name.casefold(): aliases.append(value)
    description=payload.get('description')
    if isinstance(description,str): aliases.append(description)
    elif isinstance(description,list): aliases.extend(str(x) for x in description if isinstance(x,str))
    db.execute('INSERT INTO search_documents(entity_type,entity_id,display_name,aliases,summary,source_id) VALUES(?,?,?,?,?,?)',
               (category,entity_id,name,' '.join(dict.fromkeys(aliases)),old_summary,source_id))
