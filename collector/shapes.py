"""Packs the map's borders and star lists. Neighbours share a border, so each stretch is stored once, as small
steps from point to point. Run by hand when a boundary file changes: python collector/shapes.py"""
import json, struct, sys
from pathlib import Path
import topojson
sys.path.insert(0, str(Path(__file__).parent))
from pack import var, squeeze, points
D = Path(__file__).resolve().parent.parent / "sentience/data"; K = 500; SRC = Path(__file__).resolve().parent / "shapes"
def pack(name, props):
    fc = json.loads((SRC / f"{name}.json").read_text());
    if name == "states":  # the middle point and size of each region travel with its shape
        more = {}
        for l in json.loads((SRC / "states-list.json").read_text()): more.setdefault((l[0], l[2]), []).append(l)
        for f in fc["features"]: q = more[(f["properties"]["name"], f["properties"]["country"])]; l = q.pop(0) if len(q) > 1 else q[0]; f["properties"].update(at=l[3], area=l[4])
    t = json.loads(topojson.Topology(fc, prequantize=False, topology=True).to_json()); g = next(iter(t["objects"].values()))["geometries"]
    ax, ay, lens = [], [], []; x = y = 0
    for a in t["arcs"]:
        q = []; 
        for p in a:
            r = (round(p[0] * K), round(p[1] * K))
            if not q or q[-1] != r or len(q) < 1: q.append(r)
        if len(q) == 1: q.append(q[0])
        lens.append(len(q))
        for p in q: ax.append(p[0] - x); ay.append(p[1] - y); x, y = p
    shape = []
    for f in g:
        polys = f["arcs"] if f["type"] == "MultiPolygon" else [f["arcs"]]; shape.append(len(polys))
        for p in polys:
            shape.append(len(p))
            for r in p: shape += [len(r)] + r
    meta = json.dumps([[f["properties"].get(k) for k in props] for f in g], ensure_ascii=False, separators=(",", ":")).encode()
    a, b, e, c = var(lens), var(ax), var(ay), var(shape); out = squeeze(struct.pack("<7I", len(lens), len(g), len(a), len(b), len(e), len(c), len(meta)) + a + b + e + c + meta); (D / f"{name}.bin").write_bytes(out); print(name, (SRC / f"{name}.json").stat().st_size, "->", len(out))
if __name__ == "__main__":
    pack("states", ["name", "country", "kind", "at", "area"]); pack("countries", ["name", "iso", "lake", "at", "area"]); pack("countries-far", ["name", "iso", "lake", "at", "area"])
    st = json.loads((SRC / "stars.json").read_text()); i = lambda k, m: [round((x[k] or 0) * m) for x in st]
    (D / "stars.bin").write_bytes(points([i(0, 100), i(1, 100), i(2, 100), i(3, 100), i(4, 100), [x[5] or "" for x in st], [(x[6] if len(x) > 6 else "") or "" for x in st]])); print("stars", (D / "stars.bin").stat().st_size)
    pl = sorted(json.loads((SRC / "places.json").read_text()), key=lambda p: p[3]); (D / "places.bin").write_bytes(points([[round(p[0] * 1000) for p in pl], [round(p[1] * 1000) for p in pl], [round(p[3] * 10) for p in pl], [p[2] for p in pl]])); print("places", (D / "places.bin").stat().st_size)
