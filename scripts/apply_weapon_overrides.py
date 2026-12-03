"""Merge reviewed, non-export weapon records into the normalized catalog."""
import argparse
import json
from collections import Counter
from pathlib import Path
from common import sha256, write_json


def apply_weapon_overrides(catalog_path: Path, overrides_path: Path) -> int:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    overrides = json.loads(overrides_path.read_text(encoding="utf-8"))
    if overrides.get("schemaVersion") != 1:
        raise ValueError(f"unsupported weapon override schema: {overrides.get('schemaVersion')}")
    weapons = catalog.setdefault("weapons", [])
    lookup_names = {str(item.get("lookupName", "")).casefold() for item in weapons}
    unique_names = {str(item.get("uniqueName", "")).casefold() for item in weapons}
    added = 0
    for entry in overrides.get("records", []):
        weapon = entry.get("weapon")
        if not isinstance(weapon, dict):
            raise ValueError("each weapon override needs a weapon object")
        lookup = str(weapon.get("lookupName", "")).casefold().strip()
        unique = str(weapon.get("uniqueName", "")).casefold().strip()
        if not lookup or not unique or not weapon.get("name"):
            raise ValueError("weapon overrides require name, lookupName, and uniqueName")
        if lookup in lookup_names or unique in unique_names:
            raise ValueError(f"curated weapon identity already exists: {weapon.get('name')}")
        modes = weapon.get("curatedAttackModes", [])
        mode_ids = [str(mode.get("id", "")) for mode in modes]
        if len(mode_ids) != len(set(mode_ids)) or not modes:
            raise ValueError(f"{weapon['name']} needs uniquely identified curated attack modes")
        for mode in modes:
            amounts = mode.get("damageByType", {})
            total = sum(float(amount) for amount in amounts.values())
            if abs(total - float(mode.get("baseDamage", 0))) > 0.0001:
                raise ValueError(f"{weapon['name']} mode {mode['id']} damage total does not match its damage types")
        weapons.append(weapon)
        lookup_names.add(lookup)
        unique_names.add(unique)
        added += 1

    weapons.sort(key=lambda item: (str(item.get("lookupName", "")).casefold(), str(item.get("uniqueName", "")).casefold()))
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest_path = catalog_path.parent / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        counts = manifest.setdefault("counts", {})
        counts["weapons"] = len(weapons)
        counts["weaponNamesWithDuplicates"] = sum(1 for count in Counter(item.get("lookupName") for item in weapons).values() if count > 1)
        manifest["normalizedCatalog"] = {
            "file": "catalog.json",
            "bytes": catalog_path.stat().st_size,
            "sha256": sha256(catalog_path),
        }
        write_json(manifest_path, manifest)
    return added


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("catalog", type=Path)
    parser.add_argument("overrides", type=Path)
    args = parser.parse_args()
    print(f"added {apply_weapon_overrides(args.catalog, args.overrides)} curated weapon record(s)")
