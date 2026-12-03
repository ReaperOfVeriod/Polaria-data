import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
from common import sha256

p=argparse.ArgumentParser(); p.add_argument('artifact',nargs='?',default='artifacts/local'); a=p.parse_args(); root=Path(a.artifact)
manifest=json.loads((root/'manifest.json').read_text()); db=root/manifest['database']['file']
assert sha256(db)==manifest['database']['sha256'], 'database hash mismatch'
conn=sqlite3.connect(f'file:{db.resolve()}?mode=ro',uri=True)
tables={r[0] for r in conn.execute("select name from sqlite_master where type='table'")}
required={'app_meta','sources','entities','entity_search','saved_builds','reference_scenarios','damage_observations'}
assert required <= tables, f'missing tables: {required-tables}'
counts={category:conn.execute('select count(*) from entities where category=?',(category,)).fetchone()[0] for category in ('weapon','mod','warframe','companion','enemy')}
assert all(counts[k]>0 for k in counts), counts
assert conn.execute('pragma foreign_key_check').fetchall()==[], 'foreign key violations'
names={r[0].lower() for r in conn.execute("select name from entities where category='companion'")}
assert {'venari','venari prime'} <= names, 'Venari entries missing'
assert not any('necramech' in n for n in (r[0].lower() for r in conn.execute("select name from entities where category='warframe'"))), 'Necramech leaked into Warframe registry'
assert conn.execute("select count(*) from entities where category='mod' and (lower(name) like '%necramech%' or lower(payload_json) like '%necramech%')").fetchone()[0] == 0, 'Necramech-compatible mods leaked into indexed scope'
assert conn.execute("select count(*) from entities where category='weapon' and lower(name) in ('arquebex','ironbride')").fetchone()[0] == 0, 'Necramech weapons leaked into indexed scope'
assert conn.execute("select count(*) from entities where category='relic'").fetchone()[0] == 0, 'relics leaked into indexed scope'
assert conn.execute("select count(*) from entities where category='arcane'").fetchone()[0] > 0, 'Arcane records were removed with relics'
excluded_categories=('ability_shared','avionics','focus_upgrade','mod_set','railjack_weapon','region','warframe_export')
excluded_counts={category:conn.execute('select count(*) from entities where category=?',(category,)).fetchone()[0] for category in excluded_categories}
assert all(value == 0 for value in excluded_counts.values()), f'excluded data categories remain indexed: {excluded_counts}'
assert conn.execute("select count(*) from entities where category='ability'").fetchone()[0] > 0, 'normalized Warframe ability search was removed'
enemy_names={r[0].lower() for r in conn.execute("select name from entities where category='enemy'")}
assert 'rogue voidrig' in enemy_names, 'Necramech enemy target was incorrectly removed'
assert int(conn.execute('pragma user_version').fetchone()[0])==1
overrides=json.loads((root.parent.parent/'snapshots/current/overrides/registry.json').read_text())
assert overrides['necramechPlayerEquipmentInScope'] is False
assert overrides['necramechEnemiesInScope'] is True
frame_names={r[0].lower() for r in conn.execute("select name from entities where category='warframe'")}
assert all(name.lower() in frame_names for name in overrides['frameEquipment'].keys()), 'override references unknown frame'
assert overrides['specialCompanions']['Venari']['modCompatibility'] == ['Claws']
print(json.dumps({'valid':True,'counts':counts,'databaseSha256':sha256(db)},indent=2))
