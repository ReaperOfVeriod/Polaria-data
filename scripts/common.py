import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLARIA = Path(os.environ.get("POLARIA_SOURCE_ROOT", ROOT.parent / "warframe-damage-lab"))

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

def copy_tree(src, dst):
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(src, dst)

def assemble_engine_root(snapshot, temp):
    data = temp / "data"
    for folder in ("public-export", "enemy-wiki", "weapon-wiki"):
        copy_tree(snapshot / "raw" / folder, data / folder)
    copy_tree(snapshot / "generated", data / "normalized")
    return temp

def engine(command, root):
    manifest = root / "Cargo.toml"
    subprocess.run(["cargo", "run", "--quiet", "--manifest-path", str(manifest), "--", *command], cwd=root, check=True)
