"""Fetch and normalize WARFRAME Wiki's ability maximization definitions.

The upstream page is Lua. It is evaluated with filesystem, process, package,
debug, and dynamic-loader libraries disabled, then only definitions matching
the Public Export ability catalog are emitted as JSON.
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from common import sha256, write_json

PAGE = 'Module:Maximization/data'
SOURCE_ID = 'warframe_ability_wiki'
SOURCE_URL = 'https://wiki.warframe.com/w/Special:Export/Module:Maximization/data'
XML_NS = {'mw': 'http://www.mediawiki.org/xml/export-0.11/'}


def fetch_module(destination: Path):
    request = urllib.request.Request(
        SOURCE_URL,
        headers={'User-Agent': 'PolariaData/0.1 (ability data intake; contact: oeps46@gmail.com)'},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        body = response.read()
    root = ET.fromstring(body)
    page = root.find('.//mw:page', XML_NS)
    if page is None or page.findtext('mw:title', namespaces=XML_NS) != PAGE:
        raise ValueError(f'Wiki export did not contain {PAGE}')
    revision = page.find('mw:revision', XML_NS)
    if revision is None:
        raise ValueError(f'Wiki export has no revision for {PAGE}')
    revision_id = revision.findtext('mw:id', namespaces=XML_NS)
    revision_time = revision.findtext('mw:timestamp', namespaces=XML_NS)
    content = revision.findtext('mw:text', namespaces=XML_NS)
    if not revision_id or not revision_time or not content:
        raise ValueError(f'Wiki export has incomplete revision metadata for {PAGE}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(body)
    return content, {
        'sourceId': SOURCE_ID,
        'source': 'WARFRAME Wiki',
        'page': PAGE,
        'url': 'https://wiki.warframe.com/w/Module:Maximization/data',
        'exportUrl': SOURCE_URL,
        'revisionId': revision_id,
        'revisionTimestamp': revision_time,
        'retrievedAt': datetime.now(timezone.utc).isoformat(),
        'file': destination.name,
        'bytes': len(body),
        'sha256': sha256(destination),
        'format': 'MediaWiki XML export containing Lua module source',
    }


def _lua_to_python(value):
    """Convert a Lupa value to JSON-compatible data without exposing host APIs."""
    if hasattr(value, 'items'):
        pairs = list(value.items())
        numeric = all(isinstance(key, (int, float)) and int(key) == key and key > 0 for key, _ in pairs)
        if numeric and sorted(int(key) for key, _ in pairs) == list(range(1, len(pairs) + 1)):
            return [_lua_to_python(item) for _, item in sorted(pairs)]
        converted = {}
        for key, item in pairs:
            if not isinstance(key, (str, int, float, bool)):
                raise ValueError(f'Unsupported key in Wiki Lua data: {type(key).__name__}')
            converted[str(key)] = _lua_to_python(item)
        return converted
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError(f'Unsupported value in Wiki Lua data: {type(value).__name__}')


def _evaluate_module(content):
    try:
        from lupa import LuaRuntime
    except ImportError as error:
        raise RuntimeError('Install scripts/requirements-data-intake.txt before importing Wiki ability data') from error
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False, register_builtins=False)
    # The Wiki page is treated as data, not an executable program with host access.
    lua.execute('os=nil; io=nil; package=nil; debug=nil; require=nil; dofile=nil; loadfile=nil; load=nil')
    return _lua_to_python(lua.execute(content))


def normalize_module(content, catalog, source, public_export=None):
    wiki_data = _evaluate_module(content)
    catalog_abilities = {}
    frames = list(catalog.get('warframes', []))
    # The normalized catalog intentionally hides DE's codexSecret variants,
    # while the ability table in the database still indexes their abilities.
    # Include every playable Suit from Public Export so variant-only abilities
    # (for example Excalibur Umbra's Radial Howl) receive their own Wiki data.
    if public_export:
        frames.extend(
            frame for frame in public_export.get('ExportWarframes', [])
            if frame.get('productCategory') == 'Suits'
        )
    for frame in frames:
        for slot, ability in enumerate(frame.get('abilities', [])):
            name = ability.get('abilityName')
            unique_name = ability.get('abilityUniqueName')
            if not name:
                continue
            canonical_id = f"ability:{unique_name or frame.get('name', 'unknown') + ':' + str(slot)}"
            record = catalog_abilities.setdefault(name, {'abilityIds': set(), 'frameNames': set()})
            record['abilityIds'].add(canonical_id)
            record['frameNames'].add(frame.get('name', ''))

    entries = []
    missing = []
    missing_outputs = []
    for name in sorted(catalog_abilities, key=str.casefold):
        definition = wiki_data.get(name)
        if not isinstance(definition, dict):
            missing.append(name)
            continue
        outputs = definition.get('outs')
        if not isinstance(outputs, list) or not outputs:
            missing_outputs.append(name)
        entries.append({
            'abilityName': name,
            'abilityIds': sorted(catalog_abilities[name]['abilityIds']),
            'frameNames': sorted(catalog_abilities[name]['frameNames'], key=str.casefold),
            'inputs': definition.get('ins', []),
            'outputs': outputs or [],
            'wikiDefinition': definition,
        })

    coverage = {
        'catalogUniqueAbilities': len(catalog_abilities),
        'wikiDefinitionsMatched': len(entries),
        'missingWikiDefinitions': missing,
        'definitionsWithoutOutputs': missing_outputs,
    }
    return {
        'schemaVersion': 1,
        'source': source,
        'coverage': coverage,
        'abilities': entries,
    }


def import_ability_scaling(raw_dir: Path, generated_dir: Path, catalog_path: Path):
    source_path = raw_dir / 'ability-wiki' / 'Module_Maximization_data.xml'
    content, source = fetch_module(source_path)
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    export_path = raw_dir / 'public-export' / 'ExportWarframes_en.json'
    public_export = json.loads(export_path.read_text(encoding='utf-8')) if export_path.exists() else None
    normalized = normalize_module(content, catalog, source, public_export)
    generated_dir.mkdir(parents=True, exist_ok=True)
    write_json(generated_dir / 'ability-scaling.json', normalized)
    coverage_document = {
        'source': source,
        **normalized['coverage'],
        'coveredAbilities': [entry['abilityName'] for entry in normalized['abilities']],
    }
    write_json(generated_dir / 'ability-scaling-coverage.json', coverage_document)
    manifest = {
        'sourceId': SOURCE_ID,
        'source': source['source'],
        'page': PAGE,
        'url': source['url'],
        'retrievedAt': source['retrievedAt'],
        'revisionId': source['revisionId'],
        'revisionTimestamp': source['revisionTimestamp'],
        'files': {
            source['file']: {
                'file': source['file'],
                'url': source['exportUrl'],
                'revisionId': source['revisionId'],
                'bytes': source['bytes'],
                'sha256': source['sha256'],
            }
        },
    }
    write_json(raw_dir / 'ability-wiki' / 'manifest.json', manifest)
    return normalized
