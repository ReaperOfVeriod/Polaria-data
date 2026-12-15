import argparse, hashlib, json, sqlite3
from pathlib import Path
from common import sha256

p=argparse.ArgumentParser(); p.add_argument('artifact',nargs='?',default='artifacts/local'); a=p.parse_args(); root=Path(a.artifact)
manifest=json.loads((root/'manifest.json').read_text()); db=root/manifest['database']['file']
assert sha256(db)==manifest['database']['sha256'], 'database hash mismatch'
conn=sqlite3.connect(db)
conn.execute('PRAGMA foreign_keys=ON')
tables={r[0] for r in conn.execute("select name from sqlite_master where type in ('table','view')")}
required={'game_meta','source_manifests','source_files','weapons','mods','mod_compatibility','warframes','warframe_stats','abilities','frame_abilities','ability_scalings','enemies','companions','companion_items','arcanes','incarnon_profiles','incarnon_perks','riven_stats','focus_schools','focus_nodes','focus_artifacts','search_documents','search_fts'}
assert required <= tables, f'missing schema objects: {required-tables}'
assert not ({'entities','entity_search','saved_builds','reference_scenarios','damage_observations'} & tables), 'legacy generic index or user tables leaked into game artifact'
assert conn.execute('PRAGMA user_version').fetchone()[0]==5
assert conn.execute('PRAGMA application_id').fetchone()[0]==1347378241
assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert conn.execute('PRAGMA foreign_key_check').fetchall()==[], 'foreign key violations'
counts={
  'weapon':conn.execute('select count(*) from weapons').fetchone()[0],
  'mod':conn.execute('select count(*) from mods').fetchone()[0],
  'warframe':conn.execute('select count(*) from warframes').fetchone()[0],
  'warframe_stats':conn.execute('select count(*) from warframe_stats').fetchone()[0],
  'ability':conn.execute('select count(*) from frame_abilities').fetchone()[0],
  'ability_scaling':conn.execute('select count(*) from ability_scalings').fetchone()[0],
  'enemy':conn.execute('select count(*) from enemies').fetchone()[0],
  'companion':conn.execute('select count(*) from companions').fetchone()[0],
  'companion_item':conn.execute('select count(*) from companion_items').fetchone()[0],
  'arcane':conn.execute('select count(*) from arcanes').fetchone()[0],
  'incarnon':conn.execute('select count(*) from incarnon_profiles').fetchone()[0],
  'incarnon_perk':conn.execute('select count(*) from incarnon_perks').fetchone()[0],
  'riven_stat':conn.execute('select count(*) from riven_stats').fetchone()[0],
  'focus_school':conn.execute('select count(*) from focus_schools').fetchone()[0],
  'focus_node':conn.execute('select count(*) from focus_nodes').fetchone()[0],
  'focus_artifact':conn.execute('select count(*) from focus_artifacts').fetchone()[0],
}
assert all(value>0 for value in counts.values()), counts
assert counts['warframe_stats']==counts['warframe'], counts
declared=manifest['databaseCounts']
for key, declared_key in {
    'weapon':'weapon', 'mod':'mod', 'warframe':'warframe',
    'warframe_stats':'warframe_stats', 'ability':'frame_abilities',
    'ability_scaling':'ability_scalings', 'enemy':'enemy',
    'companion':'companion', 'companion_item':'companion_item',
    'arcane':'arcane', 'incarnon':'incarnon', 'incarnon_perk':'incarnon_perk',
    'riven_stat':'riven_stat', 'focus_school':'focus_schools',
    'focus_node':'focus_nodes', 'focus_artifact':'focus_artifacts',
}.items():
  assert counts[key]==declared[declared_key], f'{key} count differs from manifest'
assert conn.execute('select count(*) from warframes w left join warframe_stats s using(frame_id) where s.frame_id is null').fetchone()[0]==0, 'every catalog Warframe must have base stats'
assert conn.execute("select count(*) from warframe_stats where source_id='public_export'").fetchone()[0]==counts['warframe']
assert conn.execute("select count(*) from warframes where name in ('Excalibur Umbra','Excalibur Prime')").fetchone()[0]==2, 'playable codex-secret Excalibur variants must remain selectable'
assert counts['focus_school']==5 and counts['focus_artifact']==5, counts
assert counts['focus_node']==105, counts
assert conn.execute("select count(*) from focus_nodes where tree_status='current'").fetchone()[0]==75, counts
assert conn.execute("select count(*) from focus_nodes where tree_status='legacy'").fetchone()[0]==30, counts
assert conn.execute("select count(*) from focus_nodes where mechanics_json != '{\"effectClass\":\"other_focus_upgrade\"}'").fetchone()[0]>0
lizzie=conn.execute("select payload_json from weapons where lower(name)='lizzie'").fetchone()
assert lizzie is not None, 'curated Temple weapon Lizzie is missing'
lizzie_payload=json.loads(lizzie[0])
assert lizzie_payload['uniqueName']=='/Lotus/Powersuits/Temple/ExaltedGuitar'
assert lizzie_payload['slot']==7 and lizzie_payload['weaponClass']=='Exalted Weapon'
assert lizzie_payload['modFamily']=='Rifle'
assert lizzie_payload['baseDamageByType']=={'Heat':85.0}
assert lizzie_payload['criticalChance']==0.35 and lizzie_payload['criticalMultiplier']==2.3
assert lizzie_payload['statusChance']==0.35 and lizzie_payload['fireRate']==8.0
assert lizzie_payload['ammoCostPerAttack']==1.0
assert lizzie_payload['curatedAttackModes'][0]['ammoCostPerAttack']==1.0
assert [mode['id'] for mode in lizzie_payload['curatedAttackModes']]==[
  'default','sonic_viral','sonic_magnetic','sonic_cold','sonic_corrosive'
]
assert all(mode['forcedProcs'] for mode in lizzie_payload['curatedAttackModes'][1:])
registry_path=Path(__file__).resolve().parents[1]/'snapshots'/manifest['snapshotId']/'overrides/registry.json'
registry=json.loads(registry_path.read_text())
lizzie_mapping=registry['frameEquipment']['Temple'][0]
assert lizzie_mapping['name']=='Lizzie' and lizzie_mapping['weaponType']=='exalted_primary'
assert lizzie_mapping['uniqueName']==lizzie_payload['uniqueName']
assert counts['ability_scaling']>0, counts
assert conn.execute('select count(*) from ability_scalings s left join abilities a using(ability_id) where a.ability_id is null').fetchone()[0]==0
if manifest.get('snapshotId') == '20261204-radial-howl':
  radial_howl=conn.execute("""
    select a.ability_unique_name,s.wiki_name,s.wiki_revision_id
    from abilities a join ability_scalings s using(ability_id)
    where a.name='Radial Howl'
  """).fetchall()
  assert radial_howl == [('/Lotus/Powersuits/Excalibur/Abilities/UmbraRadialRoarAbility','Radial Howl','2825963')], radial_howl
assert conn.execute("select count(*) from search_documents d left join abilities a on a.ability_id=d.entity_id where d.entity_type='ability' and a.ability_id is null").fetchone()[0]==0, 'ability search rows must reference canonical ability payloads'
assert conn.execute("select count(*) from mod_compatibility where lower(compatibility) like '%necramech%'").fetchone()[0]==0
assert conn.execute("select count(*) from weapons where lower(name) in ('arquebex','ironbride')").fetchone()[0]==0
assert conn.execute("select count(*) from enemies where lower(name)='rogue voidrig'").fetchone()[0]>0
assert conn.execute("select count(*) from companions where lower(name) in ('venari','venari prime')").fetchone()[0]==2
assert conn.execute('select count(*) from source_manifests').fetchone()[0]==5
assert conn.execute("select count(*) from source_files where source_id='warframe_ability_wiki'").fetchone()[0]==1
assert conn.execute('select count(*) from source_files').fetchone()[0]>0
searchable_tables=('weapons','mods','warframes','abilities','enemies','companions','companion_items','arcanes','incarnon_profiles','incarnon_perks','riven_stats')
searchable_entities=sum(conn.execute(f'select count(*) from {table}').fetchone()[0] for table in searchable_tables)
assert conn.execute('select count(*) from search_documents').fetchone()[0]==searchable_entities
assert conn.execute("select count(*) from search_fts where search_fts match 'venari'").fetchone()[0]>0
conn.execute("INSERT INTO search_fts(search_fts) VALUES('integrity-check')")
conn.commit()
overrides_path=Path(__file__).resolve().parents[1]/'snapshots'/manifest['snapshotId']/'overrides/registry.json'
overrides=json.loads(overrides_path.read_text())
assert overrides['necramechPlayerEquipmentInScope'] is False
assert overrides['necramechEnemiesInScope'] is True
frame_names={r[0].lower() for r in conn.execute('select name from warframes')}
assert all(name.lower() in frame_names for name in overrides['frameEquipment'])
assert overrides['specialCompanions']['Venari']['modCompatibility']==['Claws']
print(json.dumps({'valid':True,'schemaVersion':5,'counts':counts,'searchDocuments':conn.execute('select count(*) from search_documents').fetchone()[0],'databaseSha256':sha256(db)},indent=2))
