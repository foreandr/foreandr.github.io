"""Record real aircraft positions around a set of cities, and save satellite orbits, for Sentience.

Keeps every position with the time it was heard, and writes one small file per area.
Nothing is estimated here. adsb.lol allows 500 requests a day; an hour uses about 460.
Usage: python collector/planes.py OUT_FOLDER MINUTES
"""
import json, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from pack import orbits

RADIUS_NM = 250
STEP = 60
AREAS = [
    ("toronto", "Toronto", 43.68, -79.63, "America/Toronto"),
    ("vancouver", "Vancouver", 49.19, -123.18, "America/Vancouver"),
    ("calgary", "Calgary", 51.11, -114.02, "America/Edmonton"),
    ("winnipeg", "Winnipeg", 49.91, -97.24, "America/Winnipeg"),
    ("montreal", "Montréal", 45.47, -73.74, "America/Toronto"),
    ("halifax", "Halifax", 44.88, -63.51, "America/Halifax"),
    ("newyork", "New York", 40.64, -73.78, "America/New_York"),
    ("chicago", "Chicago", 41.98, -87.90, "America/Chicago"),
    ("losangeles", "Los Angeles", 33.94, -118.41, "America/Los_Angeles"),
    ("atlanta", "Atlanta", 33.64, -84.43, "America/New_York"),
    ("london", "London", 51.47, -0.45, "Europe/London"),
    ("frankfurt", "Frankfurt", 50.03, 8.57, "Europe/Berlin"),
    ("tokyo", "Tokyo", 35.55, 139.78, "Asia/Tokyo"),
    ("sydney", "Sydney", -33.95, 151.18, "Australia/Sydney"),
]

def ask(lat, lon):
    url = f"https://api.adsb.lol/v2/point/{lat}/{lon}/{RADIUS_NM}"
    req = urllib.request.Request(url, headers={"User-Agent": "Sentience flight recorder (github.com/foreandr)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def add(planes, reply, start):
    now = reply.get("now", time.time() * 1000) / 1000
    for a in reply.get("ac") or []:
        if a.get("t") in ("TWR", "GND") or str(a.get("category", "")).startswith("C"):
            continue  # towers and ground vehicles also broadcast
        if a.get("lat") is None or a.get("alt_baro") in (None, "ground"):
            continue
        t = round(now - a.get("seen_pos", 0) - start)
        if t < 0:
            continue
        p = planes.setdefault(a["hex"], {"f": "", "t": "", "p": []})
        p["f"] = (a.get("flight") or "").strip() or p["f"]
        p["t"] = a.get("t") or p["t"]
        if p["p"] and t <= p["p"][-1][0]:
            continue
        alt = a.get("alt_geom") or a["alt_baro"]
        p["p"].append([t, round(a["lat"] * 1e4), round(a["lon"] * 1e4), max(0, round(alt / 25))])

def pack(planes):
    """Each track is flat: time, lat, lon, height. First point in full, then differences."""
    out = []
    for h, a in planes.items():
        if len(a["p"]) < 2:
            continue
        flat, last = [], [0, 0, 0, 0]
        for q in a["p"]:
            flat += [q[i] - last[i] for i in range(4)]
            last = q
        out.append([h, a["f"], a["t"], flat])
    return out

GROUPS = ["stations", "gps-ops", "geo", "visual", "starlink"]
FIELDS = ["OBJECT_NAME", "NORAD_CAT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
          "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT"]

def satellites(out):
    """Orbits, not positions: the page can work out where each one is at any moment."""
    for g in GROUPS:
        try:
            req = urllib.request.Request(f"https://celestrak.org/NORAD/elements/gp.php?GROUP={g}&FORMAT=json",
                                         headers={"User-Agent": "Sentience (github.com/foreandr)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                rows = [[o[f] for f in FIELDS] for o in json.load(r)]
            if not rows: raise ValueError("empty")
            (out / f"sats-{g}.json").write_text(json.dumps({"at": round(time.time()), "fields": FIELDS, "rows": rows}, separators=(",", ":")))
            (out / f"sats-{g}.bin").write_bytes(orbits([dict(zip(FIELDS, r)) for r in rows], time.time()))
            print("orbits saved:", g, len(rows), flush=True)
        except Exception as e:
            print("kept the old orbits for", g, type(e).__name__, e, flush=True)
        time.sleep(2)

def main(folder, minutes):
    out = Path(folder); out.mkdir(parents=True, exist_ok=True)
    satellites(out)
    start = time.time(); state = {a[0]: [{}, 0, 0, start] for a in AREAS}  # planes, asked, answered, last answer
    n = max(4, int(minutes)); refused = 0
    for i in range(n + 1):
        # The first area every minute, the rest every second minute, spread across the minute.
        turn = [a for k, a in enumerate(AREAS) if k == 0 or k % 2 == i % 2]
        for k, (key, _, lat, lon, _) in enumerate(turn):
            wait = start + i * STEP + k * STEP / len(turn) - time.time()
            if wait > 0: time.sleep(wait)
            st = state[key]; st[1] += 1
            try:
                add(st[0], ask(lat, lon), start); st[2] += 1; st[3] = time.time(); refused = 0
            except Exception as e:
                print(i, key, type(e).__name__, e, flush=True)
                if getattr(e, "code", 0) == 429: refused += 1
        if refused >= 6:
            print("adsb.lol says that is enough for today, stopping at minute", i, flush=True); break
    index = {}
    old = out / "index.json"
    if old.exists(): index = {a["key"]: a for a in json.loads(old.read_text())["areas"]}
    good = 0
    for key, name, lat, lon, tz in AREAS:
        planes, asked, got, last = state[key]; ac = pack(planes)
        if got < 4 or got < asked * 0.6 or last - start < minutes * 60 * 0.3 or not ac:
            print("kept the old recording for", key, got, "of", asked, len(ac)); continue
        good += 1
        # The recording ends at the last answer, not when the job stopped.
        meta = dict(key=key, name=name, lat=lat, lon=lon, tz=tz, start=round(start), end=round(last), planes=len(ac))
        (out / f"{key}.json").write_text(json.dumps({**meta, "ac": ac}, separators=(",", ":")))
        index[key] = meta
    old.write_text(json.dumps({"areas": list(index.values())}, separators=(",", ":"), ensure_ascii=False))
    print("areas recorded:", good, "requests:", sum(s[1] for s in state.values()))
    if not good: sys.exit("nothing recorded, leaving the last recording in place")

if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]))
