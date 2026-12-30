"""Records about an hour of air traffic over the whole world, for Sentience to replay.

adsb.fi answers one request a second for free, each covering a circle 250 nautical miles wide. A greedy
pick of circles covers every airport with airline service, so one lap of the world takes a few minutes.
Laps repeat for the hour. Between two sightings the page draws a smooth path that leaves and arrives on
the headings the aircraft reported. Data: adsb.fi, for personal and non-commercial use with credit.
Usage: python collector/flights.py OUT_FOLDER [LAPS]
"""
import csv, io, json, math, struct, sys, time, urllib.request, zlib
from pathlib import Path

OUT = Path(sys.argv[1]); LAPS = int(sys.argv[2]) if len(sys.argv) > 2 else 6
UA = {"User-Agent": "foreandr.github.io Sentience, foreandr@users.noreply.github.com"}
def get(u, t=40):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read()
def km(a, b, c, d):
    p = math.radians; x = math.sin(p(c - a) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin(p(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, x)))
def circles():
    ap = [(float(r["latitude_deg"]), float(r["longitude_deg"]), 6 if r["type"] == "large_airport" else 1) for r in csv.DictReader(io.StringIO(get("https://davidmegginson.github.io/ourairports-data/airports.csv", 120).decode())) if r["scheduled_service"] == "yes" and r["type"] in ("large_airport", "medium_airport")]
    left = set(range(len(ap))); near = [[j for j in range(len(ap)) if abs(ap[i][0] - ap[j][0]) < 4 and km(*ap[i][:2], *ap[j][:2]) < 400] for i in range(len(ap))]; out = []
    while left:
        i = max(range(len(ap)), key=lambda i: sum(ap[j][2] for j in near[i] if j in left)); got = [j for j in near[i] if j in left]
        if not got: break
        if sum(ap[j][2] for j in got) >= 2: out.append(ap[i][:2])
        left -= set(got)
    return out
C = circles(); start = time.time(); seen = {}; quiet = {}; bad = 0; calls = 0
print(len(C), "circles", flush=True)
for lap in range(LAPS):
    if time.time() - start > 58 * 60: break
    for n, (a, o) in enumerate(C):
        if quiet.get(n, 0) >= 2: continue
        t0 = time.time()
        try: j = json.loads(get(f"https://opendata.adsb.fi/api/v3/lat/{a:.3f}/lon/{o:.3f}/dist/250")); bad = 0
        except Exception as e:
            bad += 1; print("miss", n, e, flush=True); time.sleep(min(60, 5 * bad))
            if bad > 8: sys.exit("source is refusing")
            continue
        calls += 1; at = (j.get("now") or time.time() * 1000) / 1000; ac = j.get("ac") or j.get("aircraft") or []; up = 0
        for p in ac:
            if not isinstance(p.get("alt_baro"), (int, float)) or p.get("lat") is None or (p.get("gs") or 0) < 60 or p.get("hex", "~")[0] == "~": continue
            up += 1; s = seen.setdefault(p["hex"], {"f": "", "t": "", "p": []}); s["f"] = (p.get("flight") or s["f"]).strip(); s["t"] = p.get("t") or s["t"]
            t = at - (p.get("seen_pos") or 0)
            if not s["p"] or t - s["p"][-1][0] > 45: s["p"].append((t, p["lat"], p["lon"], p["alt_baro"], p.get("track") or 0, p["gs"]))
        quiet[n] = 0 if up else quiet.get(n, 0) + 1
        time.sleep(max(0, 1.08 - (time.time() - t0)))
    print("lap", lap + 1, len(seen), "aircraft", round(time.time() - start), "s", flush=True)
end = time.time()

# Packed: one column after another, each as the change from the row before, then deflated.
def var(xs):
    b = bytearray()
    for x in xs:
        x = (x << 1) ^ (x >> 63)
        while x > 127: b.append(x & 127 | 128); x >>= 7
        b.append(x)
    return bytes(b)
def delta(xs): return [x - y for x, y in zip(xs, [0] + xs[:-1])]
A = [s for s in seen.values() if s["p"]]; A.sort(key=lambda s: (int(s["p"][0][2] // 10), s["p"][0][1])); P = [p for s in A for p in s["p"]]
cols = [var([len(s["p"]) for s in A]), var(delta([round(p[0] - start) for p in P])), var(delta([round(p[1] * 500) for p in P])), var(delta([round(p[2] * 500) for p in P])), var(delta([round(p[3] / 100) for p in P])), var([round(p[4] / 3) for p in P]), var([round(p[5] / 5) for p in P]), "\n".join(s["f"] for s in A).encode(), "\n".join(s["t"] for s in A).encode()]
z = zlib.compressobj(9, zlib.DEFLATED, -15); body = z.compress(struct.pack("<2I%dI" % len(cols), len(A), len(P), *map(len, cols)) + b"".join(cols)) + z.flush()
(OUT / "world.bin").write_bytes(body); (OUT / "world.json").write_text(json.dumps({"start": round(start), "end": round(end), "planes": len(A), "fixes": len(P), "bytes": len(body), "calls": calls, "circles": len(C)}))
print(len(A), "aircraft,", len(P), "positions,", len(body), "bytes,", calls, "calls")
