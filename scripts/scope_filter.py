"""Apply Polaria's explicit content scope to generated catalogs."""
import hashlib
import json
from pathlib import Path

RULE_ID = "polaria-content-scope-v2"
PLAYABLE_CODEX_SECRET_FRAMES = {"Excalibur Umbra", "Excalibur Prime"}

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def filter_catalog(generated: Path, warframe_export_path: Path) -> int:
    catalog_path = generated / "catalog.json"
    manifest_path = generated / "manifest.json"
    catalog = json.loads(catalog_path.read_text())
    # These are playable Warframes. DE marks them codexSecret, which caused
    # the normalizer to omit them even though the game lets players equip them.
    export = json.loads(warframe_export_path.read_text(encoding="utf-8"))
    known_frames = {frame.get("uniqueName") for frame in catalog.get("warframes", [])}
    for frame in export.get("ExportWarframes", []):
        if (frame.get("productCategory") != "Suits"
                or frame.get("name") not in PLAYABLE_CODEX_SECRET_FRAMES
                or frame.get("uniqueName") in known_frames):
            continue
        catalog.setdefault("warframes", []).append({
            "name": frame["name"],
            "uniqueName": frame["uniqueName"],
            "abilities": frame.get("abilities", []),
            "source": "ExportWarframes_en.json",
        })
        known_frames.add(frame.get("uniqueName"))
    mods = catalog.get("mods", [])
    kept = [m for m in mods if "necramech" not in str(m.get("compatibility", "")).casefold()]
    removed = len(mods) - len(kept)
    catalog["mods"] = kept
    weapons = catalog.get("weapons", [])
    kept_weapons = [w for w in weapons if not is_mech_equipment(w)]
    removed_weapons = len(weapons) - len(kept_weapons)
    catalog["weapons"] = kept_weapons
    catalog_bytes = (json.dumps(catalog, indent=2, ensure_ascii=False) + "\n").encode()
    catalog_path.write_bytes(catalog_bytes)

    manifest = json.loads(manifest_path.read_text())
    counts = manifest.setdefault("counts", {})
    counts["mods"] = len(kept)
    counts["weapons"] = len(kept_weapons)
    counts["warframes"] = len(catalog.get("warframes", []))
    counts["modNamesWithDuplicates"] = len({
        m.get("lookupName", "") for m in kept
        if sum(1 for other in kept if other.get("lookupName") == m.get("lookupName")) > 1
    })
    manifest["normalizedCatalog"] = {
        "file": "catalog.json", "bytes": len(catalog_bytes), "sha256": sha256_bytes(catalog_bytes)
    }
    prior = manifest.get("scopeFilter", {})
    manifest["scopeFilter"] = {
        "id": RULE_ID,
        "removedNecramechCompatibleMods": prior.get("removedNecramechCompatibleMods", 0) + removed,
        "removedNecramechWeapons": prior.get("removedNecramechWeapons", 0) + removed_weapons,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return removed

def is_mech_equipment(entry: dict) -> bool:
    identity = " ".join(str(entry.get(k, "")) for k in ("name", "uniqueName", "productCategory")).casefold()
    return any(term in identity for term in ("necramech", "nechrotech", "entrati mech", "arquebex", "ironbride"))

def filter_index_inputs(data_root: Path) -> dict:
    """Filter DE-export records in the build staging tree, leaving raw snapshot untouched."""
    public = data_root / "public-export"
    counts = {}
    empty_keys = {
        "ExportWarframes": "warframe_export",
        "ExportAbilities": "ability_shared",
        "ExportRailjackWeapons": "railjack_weapon",
        "ExportFocusUpgrades": "focus_upgrade",
        "ExportModSet": "mod_set",
        "ExportAvionics": "avionics",
    }
    for filename, keys in [
        ("ExportWarframes_en.json", ("ExportWarframes", "ExportAbilities")),
        ("ExportWeapons_en.json", ("ExportWeapons", "ExportRailjackWeapons")),
        ("ExportSentinels_en.json", ("ExportSentinels",)),
        ("ExportUpgrades_en.json", ("ExportUpgrades", "ExportFocusUpgrades", "ExportModSet", "ExportAvionics")),
    ]:
        path = public / filename
        if not path.exists():
            continue
        value = json.loads(path.read_text())
        for key in keys:
            entries = value.get(key)
            if not isinstance(entries, list):
                continue
            if key in empty_keys:
                kept = []
            elif key == "ExportWeapons":
                kept = [entry for entry in entries if not is_mech_equipment(entry)]
            elif key in ("ExportWarframes", "ExportAbilities"):
                kept = [entry for entry in entries if not any(term in json.dumps(entry).casefold() for term in ("necramech", "nechrotech", "entrati mech", "voidrig", "bonewidow"))]
            else:
                kept = [entry for entry in entries if not is_mech_equipment(entry)]
            counts[key] = len(entries) - len(kept)
            value[key] = kept
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    region_path = public / "ExportRegions_en.json"
    if region_path.exists():
        value = json.loads(region_path.read_text())
        records = value.get("ExportRegions", [])
        counts["ExportRegions"] = len(records)
        value["ExportRegions"] = []
        region_path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    relic_path = public / "ExportRelicArcane_en.json"
    if relic_path.exists():
        value = json.loads(relic_path.read_text())
        records = value.get("ExportRelicArcane", [])
        kept = [entry for entry in records if isinstance(entry.get("levelStats"), list)]
        counts["relics"] = len(records) - len(kept)
        value["ExportRelicArcane"] = kept
        relic_path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    return counts
