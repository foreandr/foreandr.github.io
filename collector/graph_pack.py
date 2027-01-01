"""Packs Colloquy's data. The build writes every video once per person in it and every name once per link, about 144 MB.
This keeps one copy of each and lets the page work out the rest. Nothing is lost: --check rebuilds the old files and compares.
Run: python collector/graph_pack.py graph/data [--check]     Reads p/, t/ and links.json, writes the .bin files, removes p/, s/, t/ and links.json.

people.bin  deflated: everyone's name, place on the map, home show and which videos they're in
videos.bin  videos in deflated blocks of 64, so a page can ask for just the bytes it needs
tiles.bin   the map's squares, each deflated on its own
links.bin   deflated: who is linked to whom and how often, for six degrees
index.bin   deflated: where each block and square starts
degree.bin  deflated: how many different people each person is linked to, two bytes each. The size of their circle."""
import collections, json, shutil, sys, zlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
BLOCK = 64

def deflate(b): c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()
def ints(l):
    o = bytearray()
    for v in l:
        v = v * 2 if v >= 0 else -v * 2 - 1
        while v > 127: o.append(v & 127 | 128); v >>= 7
        o.append(v)
    return bytes(o)
def read(b):
    x = m = 0
    for c in b:
        x |= (c & 127) << m; m += 7
        if c < 128: yield -(x + 1) // 2 if x & 1 else x // 2; x = m = 0
def steps(l):
    p = 0
    for v in l: yield v - p; p = v
def columns(parts):
    """A list of byte strings behind their lengths."""
    h = ints([len(parts), *map(len, parts)]); return deflate(len(h).to_bytes(4, "little") + h + b"".join(parts))
def split(b):
    b = zlib.decompress(b, -15); n = int.from_bytes(b[:4], "little"); k, *L = read(b[4:4 + n]); at = 4 + n; o = []
    for l in L: o.append(b[at:at + l]); at += l
    return o

def old(G):
    P = {}
    files = list((G / "p").glob("*.json"))
    with ThreadPoolExecutor(max_workers=16) as pool:
        for f, content in zip(files, pool.map(Path.read_bytes, files)):
            j = json.loads(content)
            P.update({int(f.stem[1:]): j} if f.stem[0] == "h" else {int(k): v for k, v in j.items()})
    return P

def pack(G):
    P = old(G); n = len(P); assert sorted(P) == list(range(n)), "people are not numbered 0 to n"
    V = {}
    for p, o in P.items():
        for x in o["v"]:
            who = sorted({*x[7], p}); V.setdefault(x[0] or (x[1], x[3], x[6], *who), [*x[:7], who])
    rows = sorted(V.values(), key=lambda x: (x[6], x[3], x[1])); mine = [[] for _ in range(n)]
    for i, x in enumerate(rows):
        for p in x[7]: mine[p].append(i)
    vid = [deflate(json.dumps(rows[i:i + BLOCK], ensure_ascii=False, separators=(",", ":")).encode()) for i in range(0, len(rows), BLOCK)]
    names = "\n".join(P[i]["n"] for i in range(n)); assert names.count("\n") == n - 1
    people = columns([names.encode(), *(ints(round(P[i]["at"][k] * 10) for i in range(n)) for k in range(3)), ints(P[i]["h"] for i in range(n)), ints(len(m) for m in mine), ints(d for m in mine for d in steps(m))])
    links = json.loads((G / "links.json").read_text(encoding="utf-8"))
    link = columns([ints(len(r) // 2 for r in links), ints(d for r in links for d in steps(r[::2])), ints(c for r in links for c in r[1::2])])
    T = sorted((tuple(map(int, f.stem.split("_"))), f) for f in (G / "t").glob("*.json"))
    with ThreadPoolExecutor(max_workers=16) as pool:
        tile = list(pool.map(lambda entry: deflate(entry[1].read_bytes()), T))
    (G / "people.bin").write_bytes(people); (G / "links.bin").write_bytes(link); (G / "videos.bin").write_bytes(b"".join(vid)); (G / "tiles.bin").write_bytes(b"".join(tile))
    (G / "index.bin").write_bytes(columns([ints(map(len, vid)), ints(t[0][0] for t in T), ints(t[0][1] for t in T), ints(t[0][2] for t in T), ints(map(len, tile))]))
    degrees(G)
    if "--check" in sys.argv: check(G, P, links, T)
    m = json.loads((G / "meta.json").read_text(encoding="utf-8")); m.pop("big", None); m.pop("per", None); m["block"] = BLOCK
    for d in ("p", "s", "t"): shutil.rmtree(G / d, ignore_errors=True)
    (G / "links.json").unlink()
    m["bytes"] = sum(f.stat().st_size for f in G.glob("*.bin")); (G / "meta.json").write_text(json.dumps(m, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for f in sorted(G.iterdir()): print(f.name, f.stat().st_size)

def degrees(G):
    """Counts everyone's links. Promotions like the UFC aren't drawn, so a link to one doesn't count."""
    G = Path(G); n, ids, _ = split((G / "links.bin").read_bytes()); ids = read(ids); n = list(read(n)); d = [0] * max(len(n), json.loads((G / "meta.json").read_text(encoding="utf-8"))["people"])
    stage = {s["p"] for s in json.loads((G / "meta.json").read_text(encoding="utf-8"))["shows"] if s.get("fight")}
    for i, k in enumerate(n):
        p = 0
        for _ in range(k):
            p += next(ids)
            if p not in stage: d[i] += 1
            if i not in stage: d[p] += 1
    (G / "degree.bin").write_bytes(deflate(b"".join(min(x, 65535).to_bytes(2, "little") for x in d))); return d

def people(G):
    """{id: {"n": name, "at": place, "h": home show, "v": [[id, title, views, day, minutes, boost, show, others], ...]}}, for the scripts that read the graph."""
    G = Path(G)
    if (G / "p").exists(): return old(G)
    names, x, y, z, h, c, m = split((G / "people.bin").read_bytes()); sizes = list(read(split((G / "index.bin").read_bytes())[0])); b = (G / "videos.bin").read_bytes(); rows = []; at = 0
    for s in sizes: rows += json.loads(zlib.decompress(b[at:at + s], -15)); at += s
    P = {}; m = read(m)
    for i, (n, a, b, d, home, k) in enumerate(zip(names.decode().split("\n"), read(x), read(y), read(z), read(h), read(c))):
        v = []; q = 0
        for _ in range(k): q += next(m); r = rows[q]; v.append([*r[:7], [p for p in r[7] if p != i]])
        P[i] = {"n": n, "at": [a / 10, b / 10, d / 10], "h": home, "v": v}
    return P

def check(G, P, links, T):
    (G / "p").rename(G / "p.old")
    try: Q = people(G)
    finally: (G / "p.old").rename(G / "p")
    more = 0
    for i, o in P.items():
        q = Q[i]; assert (o["n"], o["h"]) == (q["n"], q["h"]) and [float(a) for a in o["at"]] == q["at"], i
        key = lambda x: json.dumps([*x[:7], sorted(x[7])]); a = collections.Counter(map(key, o["v"])); b = collections.Counter(map(key, q["v"])); assert not a - b, (i, list((a - b))[:2]); more += sum((b - a).values())
        tie = collections.Counter(p for x in q["v"] for p in x[7]); assert tie == collections.Counter({l[0]: l[2] for l in o["l"]}), i
    n, ids, c = split((G / "links.bin").read_bytes()); ids = read(ids); c = read(c)
    for r, k in zip(links, read(n)):
        p = 0; s = []
        for _ in range(k): p += next(ids); s += [p, next(c)]
        assert s == r
    b = (G / "tiles.bin").read_bytes(); at = 0
    sizes = read(split((G / "index.bin").read_bytes())[4])
    with ThreadPoolExecutor(max_workers=16) as pool:
        for content, size in zip(pool.map(Path.read_bytes, (f for _, f in T)), sizes):
            assert zlib.decompress(b[at:at + size], -15) == content
            at += size
    assert at == len(b)
    print("checked", len(P), "people,", len(links), "rows of links,", len(T), "squares. Listed now but cut from the old files:", more)

if __name__ == "__main__": pack(Path(sys.argv[1]))
