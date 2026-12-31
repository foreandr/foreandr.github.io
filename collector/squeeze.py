"""Deflates every JSON file in a folder except the index files, which get a "z" mark so the page knows. Pack.json in sentience/data.js reads them.
Run: python collector/squeeze.py FOLDER"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from pack import squeeze
a = b = 0; root = Path(sys.argv[1])
for f in root.rglob("*.json"):
    if f.name == "index.json" or ".git" in f.parts: continue
    t = f.read_bytes(); z = squeeze(t); f.with_suffix(".bin").write_bytes(z); f.unlink(); a += len(t); b += len(z)
for f in root.rglob("index.json"): f.write_text(json.dumps({**json.loads(f.read_text()), "z": 1}, ensure_ascii=False, separators=(",", ":")))
print(f"{a / 1e6:.1f} MB down to {b / 1e6:.1f} MB")
