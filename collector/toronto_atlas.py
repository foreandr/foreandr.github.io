"""Everything else the City of Toronto publishes that can be put on a map or in a chart, for Sentience.

toronto.py joins records to addresses. This one packs about a hundred more datasets three ways:
  atlas/index.json   what there is, neighbourhood figures, city-wide figures
  atlas/<set>.json   one dataset, for the city view
  atlas/c/<cell>.json  every set together for a few blocks, for the street view
Left out on purpose: names, phones and emails of staff and residents, shelter addresses, records
about private houses (counted by neighbourhood instead), and anything about suicide or overdose.
Usage: python collector/toronto_atlas.py OUT_FOLDER [FOLDER_WITH_DOWNLOADS]
"""
import collections, csv, datetime, html, io, json, math, re, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path
import openpyxl
sys.path.insert(0, str(Path(__file__).parent))
from toronto import key as addr_key, cut, CELL_LON, CELL_LAT

CKAN = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/"
PAGE = "https://open.toronto.ca/dataset/"
HERE = Path(__file__).resolve().parent.parent
TODAY = datetime.date.today()
YEAR = TODAY.year
csv.field_size_limit(10**9)
GROUPS = [["safe", "Crime, fire and road safety"], ["move", "Getting around"], ["park", "Parks and nature"], ["play", "Culture and going out"],
          ["kids", "Schools and children"], ["help", "Health and help"], ["home", "Homes and building"], ["pipe", "Pipes, power and pollution"], ["hall", "City hall and boundaries"]]

class Source:
    def __init__(self, folder):
        self.dir = Path(folder); self.dir.mkdir(parents=True, exist_ok=True); self.dates = {}
        f = self.dir / "catalogue.json"
        if not f.exists(): f.write_bytes(self.get(CKAN + "package_search?rows=1000"))
        self.packs = {p["name"]: p for p in json.loads(f.read_text())["result"]["results"]}
    def get(self, url):
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "foreandr.github.io"}), timeout=400) as r: return r.read()
            except Exception:
                if i == 2: raise
                time.sleep(6)
    def file(self, pack, kind, like=""):
        name = next((n for n in sorted(self.packs, key=len) if n.startswith(pack)), None)
        if not name: raise KeyError(pack)
        xs = [x for x in self.packs[name]["resources"] if (x.get("format") or "").upper() == kind and like.lower() in x["name"].lower() and "2952" not in x["name"] and "2945" not in x["name"] and "readme" not in x["name"].lower()]
        if not xs: raise KeyError(pack + " " + kind)
        # a cached download is quicker than asking the city to build one; newest first
        x = max(xs, key=lambda x: (x["name"].lower().endswith("." + kind.lower()), "since" in x["name"].lower() or max(re.findall(r"20\d\d", x["name"]), default="") if like.endswith("20") else "", str(YEAR) in x["name"], x.get("last_modified") or ""))
        f = self.dir / f"{name}-{re.sub(r'[^a-z0-9]+', '-', like.lower())}.{kind.lower()}"
        if not f.exists(): f.write_bytes(self.get(x["url"]))
        self.dates[name] = (self.packs[name].get("last_refreshed") or x.get("last_modified") or "")[:10]
        return name, f
    def geo(self, pack, like=""):
        name, f = self.file(pack, "GEOJSON", like)
        for x in json.loads(f.read_text())["features"]:
            if x.get("geometry") and x["geometry"].get("coordinates"): yield x["geometry"], {k: val(v) for k, v in x["properties"].items()}
    def rows(self, pack, like=""):
        name, f = self.file(pack, "CSV", like)
        with open(f, encoding="utf-8-sig", errors="replace", newline="") as h:
            for r in csv.DictReader(h): yield {k: val(v) for k, v in r.items() if k}
    def js(self, pack, like=""): return json.loads(self.file(pack, "JSON", like)[1].read_text())

def val(v):
    if v is None: return ""
    v = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", html.unescape(str(v))))).strip()
    return "" if v in ("None", "none", "NULL", "N/A", "n/a", "nan") else v
def num(v):
    try: return float(re.sub(r"[^\d.\-]", "", v))
    except ValueError: return 0.0
def whole(v): return re.sub(r"\.0$", "", v)
SMALL = {"of", "and", "the", "at", "in", "on", "for", "to", "de", "la"}
def tc(v):
    """Calm down names the city stores in capitals."""
    if not v or v != v.upper(): return v
    w = re.sub(r"[A-Za-z][A-Za-z']*", lambda m: m[0].capitalize(), v)
    return re.sub(r"(?<= )(" + "|".join(SMALL) + r")(?= )", lambda m: m[0].lower(), w, flags=re.I)
def day(v): return v[:10] if re.match(r"\d{4}-\d\d-\d\d", v) else ""
def pt(g):
    c = g["coordinates"]
    while isinstance(c[0], list): c = c[0]
    return c[0], c[1]
def rings(g): return [r for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]) for r in p[:1]] if "Polygon" in g["type"] else ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"])
def thin(line, tol):
    """Douglas-Peucker, without recursion."""
    if len(line) < 3: return line
    keep = {0, len(line) - 1}; todo = [(0, len(line) - 1)]
    if line[0] == line[-1]: m = len(line) // 2; keep.add(m); todo = [(0, m), (m, len(line) - 1)]
    while todo:
        a, b = todo.pop(); (x0, y0), (x1, y1) = line[a][:2], line[b][:2]; dx, dy = (x1 - x0) * .72, y1 - y0; L = math.hypot(dx, dy) or 1e-12; best, at = 0, 0
        for i in range(a + 1, b):
            d = abs((line[i][0] - x0) * .72 * dy - (line[i][1] - y0) * dx) / L if L > 1e-9 else math.hypot((line[i][0] - x0) * .72, line[i][1] - y0)
            if d > best: best, at = d, i
        if best > tol: keep.add(at); todo += [(a, at), (at, b)]
    return [line[i] for i in sorted(keep)]
def shape(g, tol=.00004, dp=5):
    out = []
    for r in rings(g):
        t = [[round(p[0], dp), round(p[1], dp)] for p in thin(r, tol)]
        if len(t) > 1: out.append([c for p in t for c in p])
    return out
def inside(x, y, ring):
    ok = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][:2]; xj, yj = ring[j][:2]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: ok = not ok
        j = i
    return ok

class Hoods:
    def __init__(self):
        self.list = []
        for f in json.loads((HERE / "sentience/data/toronto.json").read_text())["features"]:
            r = rings(f["geometry"]); xs = [p[0] for q in r for p in q]; ys = [p[1] for q in r for p in q]
            km = sum(abs(sum(q[i][0] * q[i + 1][1] - q[i + 1][0] * q[i][1] for i in range(len(q) - 1))) / 2 for q in r) * 111.32 ** 2 * math.cos(math.radians(43.7))
            self.list.append((int(f["properties"]["HOOD_ID"]), min(xs), min(ys), max(xs), max(ys), r, km))
        self.ids = [h[0] for h in self.list]; self.memo = {}
    def at(self, x, y):
        k = (round(x, 3), round(y, 3)); near = self.memo.get(k)
        if near is None: near = self.memo[k] = [h for h in self.list if h[1] - .001 <= x <= h[3] + .001 and h[2] - .001 <= y <= h[4] + .001]
        return next((h[0] for h in near if any(inside(x, y, r) for r in h[5])), 0)

class Atlas:
    def __init__(self, src, out):
        self.s, self.out = src, Path(out) / "atlas"; (self.out / "c").mkdir(parents=True, exist_ok=True)
        self.h = Hoods(); self.sets = []; self.metrics = []; self.numbers = []; self.cells = collections.defaultdict(dict); self.failed = []
        self.by_id, self.by_key = {}, {}
        for r in src.rows("address-points"):
            g = json.loads(r["geometry"]); x, y = pt(g); a = (round(x, 5), round(y, 5)); self.by_id[r["ADDRESS_POINT_ID"]] = a; self.by_key.setdefault(addr_key(r["ADDRESS_NUMBER"], r["LINEAR_NAME_FULL"]), a)
        print("addresses", len(self.by_id), flush=True)
    def find(self, text):
        m = re.match(r"\s*(\d+)[\dA-Za-z\-/ ]*?\s+([A-Za-z].*)", text.split(",")[0]); a = m and self.by_key.get(addr_key(m[1], m[2]))
        if not a and m: a = self.by_key.get(addr_key(m[1], re.sub(r"\s+(unit|suite|#).*$", "", m[2], flags=re.I)))
        return a
    def add(self, k, group, title, pack, rows, kind="p", heavy=False, hood=None, note="", keep=True, tol=.00004, on=False):
        """rows yield (geometry or (lon,lat), title, sub, [[label, value]...], url, picture)"""
        try:
            t0 = time.time(); got = []; count = collections.Counter()
            for g, *r in rows:
                if not g: continue
                if isinstance(g, tuple): x, y, geom = g[0], g[1], None
                elif kind == "p": (x, y), geom = pt(g), None
                else:
                    geom = shape(g, tol)
                    if not geom: continue
                    mid = max(geom, key=len); i = len(mid) // 4 * 2; x, y = mid[i], mid[i + 1]
                if not (-79.7 < x < -79.0 and 43.5 < y < 43.9): continue
                r = [cut(r[0], 90), cut(r[1], 140) if len(r) > 1 else "", [[a, cut(str(b), 420)] for a, b in r[2] if b not in ("", None)] if len(r) > 2 else [], *(r[3:5] + ["", ""])[:2]]
                while len(r) > 2 and not r[-1]: r.pop()
                row = [round(x, 5), round(y, 5), *r]
                if hood: count[self.h.at(x, y)] += 1
                if geom: row = [round(x, 5), round(y, 5), *(r + [[], "", ""][len(r) - 2:] if len(r) < 5 else r), geom]
                got.append(row)
            if not got: raise ValueError("empty")
            name = next((n for n in sorted(self.s.packs, key=len) if n.startswith(pack)), pack)
            if keep:
                self.sets.append({"k": k, "g": group, "n": title, "c": len(got), "t": kind, "u": name, "d": self.s.dates.get(name, ""), **({"s": note} if note else {}), **({"h": 1} if heavy else {}), **({"on": 1} if on else {})})
                if not heavy: self.dump(f"{k}.json", got)
                if kind != "a":
                    for row in got: self.cells[f"{int((row[0] + 80) / CELL_LON)}_{int((row[1] - 43) / CELL_LAT)}"].setdefault(k, []).append(row)
            if hood: self.metric(k, group, hood[0], name, [count[i] for i in self.h.ids], hood[1], count=True)
            print(f"{k:14}{len(got):7}  {time.time() - t0:.0f}s", flush=True)
        except Exception as e:
            self.failed.append(k); print("FAILED", k, type(e).__name__, str(e)[:120], flush=True)
    def metric(self, k, group, title, pack, v, per="", count=False, unit="", note="", when=""):
        name = next((n for n in sorted(self.s.packs, key=len) if n.startswith(pack)), pack)
        self.metrics.append({"k": k, "g": group, "n": title, "per": per, "unit": unit, "u": name, "d": when or self.s.dates.get(name, ""), "v": v, **({"c": 1} if count else {}), **({"s": note} if note else {})})
    def figure(self, group, title, value, sub, pack, spark=None, unit=""):
        name = next((n for n in sorted(self.s.packs, key=len) if n.startswith(pack)), pack)
        self.numbers.append([group, title, value, sub, name, [round(x, 4) for x in spark] if spark else [], unit])
    def dump(self, name, v): (self.out / name).write_text(json.dumps(v, separators=(",", ":"), ensure_ascii=False))

def build(out, folder):
    s = Source(folder); A = Atlas(s, out); G, R, add = s.geo, s.rows, A.add
    def attempt(fn):
        try: fn()
        except Exception as e: A.failed.append(fn.__name__); print("FAILED", fn.__name__, type(e).__name__, str(e)[:160], flush=True)
    five = str(YEAR - 5)

    # ---- crime, fire and road safety ----
    add("shootings", "safe", "Shootings", "shootings-firearm", ((g, "Shooting" if p["EVENT_TYPE"].lower().startswith("shoot") else tc(p["EVENT_TYPE"]), f'{p["OCC_DATE"]}, {p["OCC_TIME_RANGE"].lower()}', [["Killed", whole(p.get("DEATH", ""))], ["Hurt", whole(p.get("INJURIES", ""))], ["Police division", p["DIVISION"]]]) for g, p in G("shootings-firearm") if p["OCC_YEAR"] >= five), note="Moved to the nearest intersection by police. The last five years.")
    add("homicides", "safe", "Homicides", "police-annual-statistical-report-homicide", ((g, "Homicide", f'{p["OCC_MONTH"]} {whole(p["OCC_DAY"])}, {p["OCC_YEAR"]}: {p["HOMICIDE_TYPE"].lower()}', []) for g, p in G("police-annual-statistical-report-homicide", "Homicides") if p["OCC_YEAR"] >= str(YEAR - 10)), note="Moved to the nearest intersection by police. The last ten years.")
    def crashes():
        ev = {}
        for r in R("motor-vehicle-collisions-involving-killed"):
            if r["accdate"][:4] < five: continue
            e = ev.setdefault(r["collision_id"], [r, [], 0, 0]); e[1].append(r["road_user"]); e[2] += r["injury"] == "Fatal"; e[3] += r["injury"] == "Major"
        for r, who, dead, bad in ev.values():
            kinds = [w for w in ("pedestrian", "cyclist", "motorcyclist") if w in who]
            yield (float(r["longitude"]), float(r["latitude"])), "Fatal collision" if dead else "Serious collision", f'{r["accdate"][:10]}, {tc(r["stname1"])}' + (f' at {tc(r["stname2"])}' if r["stname2"] else ""), [["Killed", dead or ""], ["Seriously hurt", bad or ""], ["Involved", ", ".join(kinds)], ["What happened", r["impactype"]], ["Light", r["light"]], ["Road surface", r["rdsfcond"]]]
    add("crashes", "safe", "Serious road collisions", "motor-vehicle-collisions-involving-killed", crashes(), hood=("Serious collisions, five years", "km2"), note="Collisions where someone was killed or seriously hurt. The last five years.")
    add("thefts", "safe", "Theft from vehicles", "theft-from-motor-vehicle", ((g, "Theft from a vehicle", "") for g, p in G("theft-from-motor-vehicle") if p["OCC_YEAR"] == str(YEAR - 1)), hood=(f"Thefts from vehicles, {YEAR - 1}", "k"), keep=False)
    add("biketheft", "safe", "Bike thefts", "bicycle-thefts", ((g, "Bike stolen", f'{p["OCC_DATE"]}, {p["PREMISES_TYPE"].lower()}', [["Value reported", "$" + f'{num(p["BIKE_COST"]):,.0f}' if num(p["BIKE_COST"]) else ""], ["Make", tc(p["BIKE_MAKE"]) if len(p["BIKE_MAKE"]) > 3 else ""]]) for g, p in G("bicycle-thefts") if p["OCC_YEAR"] >= str(YEAR - 2)), hood=("Bikes stolen since " + str(YEAR - 2), "k"), note="Reported thefts, moved to the nearest intersection. Most stolen bikes are never reported.")
    add("fires", "safe", "Fires", "fire-incidents", (((num(r["Longitude"]), num(r["Latitude"])), "Fire", f'{day(r["TFS_Alarm_Time"])}, {r["Intersection"]}', [["Where it started", re.sub(r"^\d+ - ", "", r.get("Area_of_Origin", ""))], ["Property", re.sub(r"^\d+ - ", "", r["Property_Use"])], ["Possible cause", re.sub(r"^\d+ - ", "", r.get("Possible_Cause", ""))], ["Damage, estimated", "$" + f'{num(r.get("Estimated_Dollar_Loss", "")):,.0f}' if num(r.get("Estimated_Dollar_Loss", "")) else ""]]) for r in R("fire-incidents") if r["TFS_Alarm_Time"][:4] >= "2021" and "Fire" in r["Final_Incident_Type"]), hood=("Fires since 2021", "k"), note="Placed at the nearest intersection. The city publishes these late, so the newest years are missing.")
    add("firestations", "safe", "Fire stations", "fire-station-locations", ((g, "Fire station " + p["STATION"], p["ADDRESS"], [["Built", whole(p["YEAR_BUILD"])]]) for g, p in G("fire-station-locations")))
    add("ambulance", "safe", "Ambulance stations", "ambulance-station-locations", ((g, p["EMS_NAME"], p["ADDRESS_FULL"]) for g, p in G("ambulance-station-locations")))
    add("police", "safe", "Police stations", "police-facility-locations", ((g, p["FACILITY"], p["ADDRESS"]) for g, p in G("police-facility-locations")))
    add("hydrants", "safe", "Fire hydrants", "fire-hydrants", ((g, "Fire hydrant", tc(p["LOCDESC"])) for g, p in G("fire-hydrants")), heavy=True, hood=("Fire hydrants", "km2"))
    add("redlight", "safe", "Red light cameras", "red-light-cameras", ((g, "Red light camera", p["NAME"], [["Working since", day(p["ACTIVATION_DATE"])]]) for g, p in G("red-light-cameras")))
    add("speedcams", "safe", "Speed camera spots", "automated-speed-enforcement", ((g, "Speed camera", p["location"], [["Status", p["Status"]]]) for g, p in G("automated-speed-enforcement")), note="As the city's own file lists them. Ontario ended speed cameras in November 2025, so read the status with care.")
    add("speedsigns", "safe", "Your-speed signs by schools", "school-safety-zone-watch-your-speed-program-locations", ((g, "Your-speed sign", p["address"], [["Speed limit", whole(p["speed_limit"]) + " km/h" if p["speed_limit"] else ""], ["Up since", day(p["start_date"])]]) for g, p in G("school-safety-zone-watch-your-speed-program-locations")))
    add("cams", "safe", "Traffic cameras", "traffic-cameras", ((g, tc(p["MAINROAD"]) + " at " + tc(p["CROSSROAD"]), "Traffic camera", [], "", re.sub("^http:", "https:", p["IMAGEURL"])) for g, p in G("traffic-cameras")), note="The picture is the city's own, refreshed every few minutes.", on=True)

    # ---- getting around ----
    def transit():
        z = zipfile.ZipFile(s.file("ttc-routes-and-schedules", "ZIP")[1]); tab = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
        routes = {r["route_id"]: r for r in tab("routes.txt")}; cal = {r["service_id"] for r in tab("calendar.txt") if r["wednesday"] == "1"}
        trips = {}; best = {}
        for r in tab("trips.txt"):
            trips[r["trip_id"]] = (r["route_id"], r["service_id"] in cal)
            best.setdefault(r["route_id"], collections.Counter())[r["shape_id"]] += 1
        stops = {r["stop_id"]: r for r in tab("stops.txt")}; n = collections.Counter(); by = collections.defaultdict(set)
        rd = csv.reader(io.TextIOWrapper(z.open("stop_times.txt"), "utf-8-sig")); next(rd)
        for r in rd:
            t = trips.get(r[0])
            if t: by[r[3]].add(t[0]); n[r[3]] += t[1]
        want = {sh: rid for rid, c in best.items() for sh, _ in c.most_common(2 if routes[rid]["route_type"] != "1" else 1)}; pts = collections.defaultdict(list)
        for r in tab("shapes.txt"):
            if r["shape_id"] in want: pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lon"]), float(r["shape_pt_lat"])))
        daily = collections.Counter(t[0] for t in trips.values() if t[1])
        line = lambda kinds: (({"type": "LineString", "coordinates": [[x, y] for _, x, y in sorted(p)]}, routes[want[sh]]["route_short_name"] + " " + routes[want[sh]]["route_long_name"], f"{daily[want[sh]]:,} trips on a weekday") for sh, p in pts.items() if routes[want[sh]]["route_type"] in kinds)
        delay = collections.Counter(); back = str(TODAY - datetime.timedelta(days=365)); why = collections.Counter(); lines = collections.Counter(); month = collections.Counter()
        for r in R("ttc-subway-delay-data"):
            m = num(r["Min Delay"]); month[r["Date"][:7]] += m
            if r["Date"] >= back: delay[re.sub(r" STATION.*| STN.*", "", r["Station"].upper())] += m; lines[r["Line"]] += m
        rail = lambda i: any(routes[x]["route_type"] == "1" for x in by[i])
        seen = {}
        for i, r in stops.items():
            if i in by and rail(i): k = re.sub(r"( Station)? - .*| Station.*", "", r["stop_name"], flags=re.I).strip(); a = seen.setdefault(k, [float(r["stop_lon"]), float(r["stop_lat"]), 0, set()]); a[2] += n[i]; a[3] |= {routes[x]["route_long_name"] for x in by[i] if routes[x]["route_type"] == "1"}
        add("subway", "move", "Subway stations", "ttc-routes-and-schedules", (((a[0], a[1]), k + " station", ", ".join(sorted(a[3])), [["Trains on a weekday", f"{a[2]:,}"], ["Delays, past year", f'{delay[k.upper()] / 60:.0f} hours added up' if delay[k.upper()] else ""]]) for k, a in seen.items()), on=True, note="Trains from the current schedule. Delays from the TTC's own log.")
        add("rail", "move", "Subway and streetcar lines", "ttc-routes-and-schedules", line("012"), kind="l", tol=.00006)
        add("busroutes", "move", "Bus routes", "ttc-routes-and-schedules", line("3"), kind="l", tol=.0001)
        add("stops", "move", "Transit stops", "ttc-routes-and-schedules", (((float(r["stop_lon"]), float(r["stop_lat"])), r["stop_name"], "Routes " + ", ".join(sorted({routes[x]["route_short_name"] for x in by[i]}, key=lambda v: (len(v), v))), [["Stops made on a weekday", f"{n[i]:,}"]]) for i, r in stops.items() if i in by and not rail(i)), heavy=True)
        dep = collections.Counter()
        for i, r in stops.items():
            if n[i]: dep[A.h.at(float(r["stop_lon"]), float(r["stop_lat"]))] += n[i]
        A.metric("ttcdep", "move", "TTC departures on a weekday", "ttc-routes-and-schedules", [dep[i] for i in A.h.ids], "km2", count=True)
        ms = sorted(month)[:-1]; A.figure("move", "Subway delays, " + ms[-1], round(month[ms[-1]] / 60), "hours, every logged delay added up", "ttc-subway-delay-data", [month[m] / 60 for m in ms], "h")
        top = delay.most_common(1)[0]; A.figure("move", "Most delayed subway stop", tc(top[0]), f"{top[1] / 60:.0f} hours of delay logged there in a year", "ttc-subway-delay-data")
    attempt(transit)
    add("cycling", "move", "Bike lanes and trails", "cycling-network", ((g, p["STREET_NAME"], p["INFRA_HIGHORDER"], [["From", p["FROM_STREET"]], ["To", p["TO_STREET"]], ["Built", whole(p["INSTALLED"])], ["Upgraded", whole(p["UPGRADED"])]]) for g, p in G("cycling-network")), kind="l")
    add("bikeracks", "move", "Big bike racks", "bicycle-parking-high-capacity", ((g, "Bike parking for " + whole(p["BICYCLE_CAPACITY"]), p["ADDRESS_FULL"], [["Type", p["PARKING_TYPE"]], ["Put in", whole(p["YEAR_INSTALLED"])]]) for g, p in G("bicycle-parking-high-capacity")))
    add("bikerings", "move", "Bike rings and posts", "street-furniture-bicycle", (((lambda c: (c[0], c[1]))(pt(json.loads(r["geometry"]))), "Bike " + (r["ASSETTYPE"] or "rack").lower(), (r["ADDRESSNUMBERTEXT"] + " " + r["ADDRESSSTREET"]).strip()) for r in R("street-furniture-bicycle") if r["geometry"]), heavy=True)
    add("bikestations", "move", "Indoor bike stations", "bicycle-parking-bike-stations", ((g, p["ADDRESS_FULL"], f'Secure parking for {whole(p["BIKE_CAPACITY"])} bikes') for g, p in G("bicycle-parking-bike-stations")))
    add("bikecount", "move", "Bike counters", "permanent-bicycle-counters", ((g, p["location_name"], p["direction"] + " bikes counted all day", [["Counting since", p["first_active"]], ["Last heard from", p["last_active"]]]) for g, p in G("permanent-bicycle-counters")))
    add("bikeshops", "move", "Bike shops", "bicycle-shops", ((g, p["NAME"], p["ADDRESS_FULL"], [["Rents bikes", p["RENTAL"].title()]]) for g, p in G("bicycle-shops")))
    add("chargers", "move", "City car chargers", "city-operated-electric", ((g, p["Location"], p["Type"], [["Level 2 plugs", whole(p["Level2_Charging_Ports"])], ["Fast plugs", whole(p["Level3_Charging_Ports"])]]) for g, p in G("city-operated-electric")))
    add("greenp", "move", "Green P car parks", "green-p-parking", (((float(c["lng"]), float(c["lat"])), c["address"], c["rate"], [["Spaces", c["capacity"]], ["Type", c["carpark_type_str"]], ["Height limit", c["max_height"] + " m" if num(c["max_height"] or "0") else ""]]) for c in s.js("green-p-parking", "2019")["carparks"] if c["lat"]), note="The city's file is from 2019. Prices have gone up since.")
    add("signals", "move", "Traffic lights", "traffic-signals-tabular", ((pt(json.loads(r["geometry"])), "Traffic light", tc(r["MAIN_STREET"]) + (" at " + tc(r["SIDE1_STREET"]) if r["SIDE1_STREET"] else "")) for r in R("traffic-signals-tabular", "Traffic Signal") if r["geometry"] and "MAIN_STREET" in r))
    add("junctions", "move", "Traffic at intersections", "traffic-volumes-at-intersections", (((num(r["longitude"]), num(r["latitude"])), r["location_name"], f'{num(r["total_vehicle"]):,.0f} vehicles in {num(r["count_duration"]):.0f} hours', [["Counted", r["latest_count_date"]], ["People on foot", f'{num(r["total_pedestrian"]):,.0f}'], ["Bikes", f'{num(r["total_bike"]):,.0f}'], ["Busiest evening hours start", r["pm_peak_start"][-8:-3]]]) for r in R("traffic-volumes-at-intersections", "most_recent")))
    speeds = collections.defaultdict(list)
    def counts():
        for r in R("traffic-volumes-midblock", "most_recent"):
            x, y = num(r["longitude"]), num(r["latitude"])
            if r["latest_count_date_start"] >= str(YEAR - 6) and num(r["avg_85th_percentile_speed"]): speeds[A.h.at(x, y)].append(num(r["avg_85th_percentile_speed"]))
            yield (x, y), r["location_name"], f'{num(r["avg_daily_vol"]):,.0f} vehicles a day', [["Counted", r["latest_count_date_start"]], ["Average speed", f'{num(r["avg_speed"]):.0f} km/h' if num(r["avg_speed"]) else ""], ["One in seven go faster than", f'{num(r["avg_85th_percentile_speed"]):.0f} km/h' if num(r["avg_85th_percentile_speed"]) else ""]]
    add("streets", "move", "Traffic and speed on streets", "traffic-volumes-midblock", counts(), heavy=True)
    if speeds: A.metric("speeding", "move", "Speed the fastest 15% pass", "traffic-volumes-midblock", [round(sorted(v)[len(v) // 2], 1) if len(v := speeds.get(i, [])) > 4 else None for i in A.h.ids], unit="km/h", note="The middle of all streets counted in the last six years.")
    add("bridges", "move", "Bridges", "bridge-structure", ((g, p["STR_USE"] or p["STR_TYPE"], p["LOC_DESC"], [["Built", whole(p["YEAR_BUILT"])], ["Condition", p["CONDITION"]], ["Last inspected", whole(p["LAST_INSP"])], ["Next", whole(p["NEXT_INSP"])]]) for g, p in G("bridge-structure")))
    work = lambda pack: ((g, tc(re.sub(r"\s*From:.*", "", p["LOCATION"])), p["PROJECT"] + ", " + p["DURATION/ Construction Timeline"], [["Stretch", p["LOCATION"][p["LOCATION"].find("From:"):] if "From:" in p["LOCATION"] else ""], ["What", p["DETAILS"]], ["Status", p["STATUS"]]]) for g, p in G(pack))
    add("roadworks", "move", "Roads being rebuilt", "road-reconstruction-program", work("road-reconstruction-program"), kind="l")
    add("repaving", "move", "Roads being repaved", "road-resurfacing-program", work("road-resurfacing-program"), kind="l")
    add("sidewalks", "move", "New sidewalks", "sidewalk-construction-program", work("sidewalk-construction-program"), kind="l")
    add("permitpark", "move", "Permit parking areas", "on-street-permit-parking", ((g, "Permit area " + p["AREA_NAME"], "Overnight street parking by permit") for g, p in G("on-street-permit-parking")), kind="a")
    add("slowzones", "move", "Lower speed limit areas", "area-speed-limit", ((g, p["WARD_NAME"], p["STATUS"], [["Detail", p["STATUS_DETAILS"]]]) for g, p in G("area-speed-limit")), kind="a", tol=.0001)

    # ---- parks and nature ----
    add("green", "park", "Parks and green space", "green-spaces", ((g, tc(p["AREA_NAME"]), tc(p["AREA_CLASS"])) for g, p in G("green-spaces") if p["AREA_NAME"]), kind="a", tol=.00008)
    trees = {}; size = collections.defaultdict(list); kinds = collections.Counter()
    def tree():
        sp = {}; cells = collections.defaultdict(list); n = collections.Counter()
        for g, p in G("street-tree-data"):
            x, y = pt(g); d = int(num(p["TREE_SIZE_DBH"])); k = p["SPECIES_COMMON_NAME"]
            if k: k = " ".join(reversed([w.strip() for w in k.split(",", 1)]))
            kinds[k] += 1; i = sp.setdefault(k, len(sp)); cells[f"{int((x + 80) / CELL_LON)}_{int((y - 43) / CELL_LAT)}"] += [round((x + 80) * 1e5), round((y - 43) * 1e5), i, min(d, 400)]
            h = A.h.at(x, y); n[h] += 1
            if d: size[h].append(d)
        (A.out / "t").mkdir(exist_ok=True)
        for c, v in cells.items(): A.dump(f"t/{c}.json", v)
        A.dump("trees.json", list(sp))
        name = "street-tree-data"; A.sets.append({"k": "trees", "g": "park", "n": "Street trees", "c": sum(n.values()), "t": "tree", "h": 1, "u": name, "d": s.dates[name], "s": "Trees on city land by the road. Trees in parks, ravines and gardens are not counted."})
        A.metric("trees", "park", "Street trees", name, [n[i] for i in A.h.ids], "km2", count=True)
        A.metric("treesize", "park", "Street tree trunk width", name, [round(sum(size[i]) / len(size[i]), 1) if size[i] else None for i in A.h.ids], unit="cm")
        t = kinds.most_common(1)[0]; A.figure("park", "Street trees", sum(n.values()), f"{len(sp):,} kinds. The most common is {t[0]}, {t[1]:,} of them", name)
        print("trees", sum(n.values()), flush=True)
    attempt(tree)
    add("rec", "park", "Parks and rec centres", "parks-and-recreation-facilities", ((g, tc(p["ASSET_NAME"]), p["TYPE"], [["Has", p["AMENITIES"]], ["Address", p["ADDRESS"]]], p["URL"]) for g, p in G("parks-and-recreation-facilities")), hood=("Parks and rec centres", "k"))
    add("dogs", "park", "Off-leash dog areas", "off-leash-areas", ((g, p["location_name"], p["surface_material"] + (", lit at night" if p["lit_area"] == "Yes" else ""), [["Fence", p["fenced_perimeter"]], ["Small dog area", p["small_dog_area"]], ["Size", f'{num(p["area_sqm"]):,.0f} m²' if num(p["area_sqm"]) else ""]], p["url"]) for g, p in G("off-leash-areas")))
    add("washrooms", "park", "Public washrooms in parks", "washroom-facilities", ((g, p["AssetName"] or p["LOCATION"], p["HOURS"], [["Where", p["LOCATION_DETAILS"]], ["Accessible", p.get("ACCESSIBLE", "")]], p["URL"]) for g, p in G("washroom-facilities")))
    add("fountains", "park", "Drinking fountains", "parks-drinking-fountains", ((g, tc(p["LOCATION"]), p["TYPE"], [["Where", p["LOCATION_DETAILS"]], ["Right now", p["Reason"]]]) for g, p in G("parks-drinking-fountains")))
    add("rinks", "park", "Outdoor rinks", "outdoor-artificial-ice-rinks", ((g, tc(p["Public Name"]), p["Address"], [["Boards", p["Boards (Ice Rink)"]], ["Lit", p["Rink is Lit"]]]) for g, p in G("outdoor-artificial-ice-rinks")))
    add("arenas", "park", "Arenas", "indoor-ice-rinks", ((g, tc(p["Public Name"]), tc(p["Address"]), [["Ice", f'{whole(p["Pad Length"])} by {whole(p["Pad Width"])} ft' if p["Pad Length"] else ""]]) for g, p in G("indoor-ice-rinks")))
    add("tennis", "park", "Tennis courts", "tennis-courts-facilities", ((g, p["Name"], f'{whole(p["Courts"])} courts, {p["Type"].lower()}', [["Lights", p["Lights"]], ["Open in winter", p["WinterPlay"]]]) for g, p in G("tennis-courts-facilities")))
    def pools():
        last = {}
        for g, p in G("swimsafe"):
            k = (p["facilityName"], p["address"], p["type"]); o = last.get(k)
            if not o or p["insDate"] > o[1]["insDate"]: last[k] = (g, p, set())
            if p["defDesc"] and last[k][1]["insDate"] == p["insDate"]: last[k][2].add(p["defDesc"])
        for (n, a, t), (g, p, bad) in last.items():
            if p["insDate"] >= str(YEAR - 3): yield g, tc(n), t + ": " + p["insStatus"], [["Inspected", p["insDate"]], ["Address", tc(a)], ["Problems found", "; ".join(sorted(bad)[:4])]]
    add("pools", "park", "Pools and spas, inspected", "swimsafe", pools(), note="Every pool open to more than one household, condo pools included.")
    def beaches():
        last = {}; hist = collections.defaultdict(list)
        for r in R("toronto-beaches-water-quality"):
            if not r["geometry"] or not r["eColi"]: continue
            hist[r["beachName"], r["collectionDate"]].append(num(r["eColi"])); last[r["beachName"]] = pt(json.loads(r["geometry"]))
        for b, at in last.items():
            ds = sorted(d for n, d in hist if n == b); y = ds[-1][:4]; v = [sum(hist[b, d]) / len(hist[b, d]) for d in ds if d[:4] == y]; bad = sum(x > 100 for x in v)
            yield at, b, f"{bad} of {len(v)} days over the limit in {y}", [["Last test", ds[-1]], ["E. coli that day", f"{v[-1]:.0f} per 100 ml"], ["City limit", "100 per 100 ml"]]
    add("beaches", "park", "Beach water tests", "toronto-beaches-water", beaches(), on=True)
    def ticks():
        seen = {}
        for g, p in G("blacklegged-tick"):
            a = seen.setdefault(p["Park Location"], [g, [], 0, 0]); a[1].append(p["Year"]); a[2] += num(p["Total BLTs"]); a[3] += num(p["# Positive"])
        for k, (g, y, n, pos) in seen.items(): yield g, k, f"{n:.0f} blacklegged ticks found", [["Searched", f"{len(y)} years, last in {max(y)}"], ["Carried Lyme bacteria", f"{pos:.0f}"]]
    add("ticks", "park", "Tick searches", "blacklegged-tick", ticks())
    add("gardens", "park", "Pollinator gardens", "pollinateto", ((g, p["PROJECT_NAME"], p["GARDEN_TYPE"], [["Group", p["GROUP_NAME"]], ["Funded", whole(p["YEAR_FUNDED"])]]) for g, p in G("pollinateto")))
    add("wild", "park", "Protected natural areas", "environmentally-significant", ((g, p["ESA_NAME"], "Environmentally significant area") for g, p in G("environmentally-significant")), kind="a", tol=.0001)
    add("parkwork", "park", "Park projects", "park-and-recreation-facility-projects", ((g, p["project_name"], p["status"], [["Plan", p["description"]]], p["project_url"]) for g, p in G("park-and-recreation-facility-projects")))
    def rain():
        a = {}
        for r in R("rain-gauge", str(YEAR)):
            v = a.setdefault(r["name"], [num(r["longitude"]), num(r["latitude"]), 0, collections.Counter()]); f = num(r["rainfall"])
            if f: v[2] += f; v[3][r["date"][:10]] += f
        for n, (x, y, t, d) in a.items():
            w = d.most_common(1); yield (x, y), f"{t:,.0f} mm of rain in {YEAR}", "Rain gauge", [["Wettest day", f"{w[0][0]}, {w[0][1]:.0f} mm" if w else ""], ["Days with rain", sum(v > .2 for v in d.values())]]
    add("rain", "park", "Rain gauges", "rain-gauge-locations-and-precipitation", rain(), note="Snow is undercounted by gauges like these.")

    # ---- culture and going out ----
    def events():
        lo, hi = str(TODAY), str(TODAY + datetime.timedelta(days=45)); seen = {}
        for e in s.js("festivals-events", "feed")["value"]:
            a, b = (e.get("event_startdate") or "")[:10], (e.get("event_enddate") or "")[:10]; d = (e.get("calendar_date_group") or "")[:10]
            if e.get("event_status") != "Approved" or not e.get("event_locations") or not (lo <= d <= hi): continue
            k = e.get("event_name"); o = seen.get(k)
            if not o or d < o[0]: seen[k] = (d, e)
        for k, (d, e) in seen.items():
            L = e["event_locations"][0]
            try: q = json.loads(L["location_gps"])[0]; at = (float(q["gps_lng"]), float(q["gps_lat"]))
            except Exception: at = A.find(L.get("location_address") or "")
            if at: yield at, val(k), f'{d}, {val(L.get("location_name"))}', [["About", val(e.get("short_description"))], ["Free", e.get("free_event")], ["Runs until", (e.get("event_enddate") or "")[:10]], ["Kind", ", ".join(e.get("event_category") or [])]], (e.get("event_website") or "") if str(e.get("event_website")).startswith("http") else ""
    add("events", "play", "Events in the next six weeks", "festivals-events", events(), on=True)
    add("art", "play", "Public art", "public-art", ((g, p["TITLE"] or "Untitled", ", ".join(x for x in (p["ARTIST"], whole(p["YEAR"])) if x), [["Made of", p["MEDIUM"]], ["Type", p["ARTWORK_TYPE"]], ["Where", p["ADDRESS"]]], "", p["IMAGE_URL"] if p["IMAGE_URL"].startswith("https") else "") for g, p in G("public-art")))
    add("sights", "play", "Attractions", "places-of-interest", ((g, p["NAME"], p["CATEGORY"], [["About", p["ATTRACTION"]]], p["WEBSITE"]) for g, p in G("places-of-interest")))
    add("music", "play", "Music venues and studios", "music-venues", ((g, p["NAME"], p["CATEGORY"], [["Address", p["ADDRESS"]]], p["WEBSITE"]) for g, p in G("music-venues")))
    add("hotspots", "play", "Local stories and murals", "cultural-hotspot", ((g, p["SiteName"], p["Interests"], [["Story", p["Description"]], ["Address", p["Address"]]]) for g, p in G("cultural-hotspot")))
    add("stroll", "play", "Walking tour stops", "strollto", ((g, p["Title"], p["Neighbourhood"], [["About", p["Description"]]], "", p["IMAGE_URL"] if p["IMAGE_URL"].startswith("https") else "") for g, p in G("strollto")))
    def open_doors():
        for d in s.js("doors-open-toronto-2019"):
            ad = d.get("dot_Address") or {}; at = None
            try: at = (float(ad["dot_Longitude"]), float(ad["dot_Latitude"]))
            except Exception: at = A.find(val(ad.get("dot_FullAddress") or ad.get("dot_streetAddress") or ""))
            y = d.get("dot_yearBuilt") or d.get("dot_YearBuilt") or ""
            if at: yield at, val(d.get("dot_buildingName") or d.get("dot_BuildingName") or d.get("dot_Name") or ""), "Open house building", [["Story", " ".join(map(val, d.get("dot_FullDescription") or []))], ["Built", val(y)]]
    add("doors", "play", "Notable buildings", "doors-open-toronto-2019", ((a, b, *c) for a, b, *c in open_doors() if b), note="From the Doors Open program of 2019.")
    add("museums", "play", "City museums", "museums-and-cultural", ((A.find(r["Address"]), r["Museums and Cultural Centres"], r["Address"], [["Hours", r["Hours"]], ["Accessible", r["Accessible?"]]]) for r in R("museums-and-cultural")))
    add("patios", "play", "Patios", "cafeto", ((g, tc(p["OPERATOR_NAME"]), p["INTERVENTION_TYPE"], [["Address", tc(p["MUNICIPAL_ADDRESS"])]]) for g, p in G("cafeto")))
    add("worship", "play", "Places of worship", "places-of-worship", ((g, p["FTH_ORGANIZATION"], p["FTH_FAITH"], [["Address", p["ADDRESS_FULL"]]]) for g, p in G("places-of-worship")))
    add("popsplaces", "play", "Private land open to all", "privately-owned", ((g, p["AREA_NAME"], "Privately owned, open to the public", [["Since", whole(p["IBMS_YEAR"])]]) for g, p in G("privately-owned")), kind="a", tol=.00001)
    add("bias", "play", "Shopping districts", "business-improvement-areas", ((g, p["AREA_NAME"], "Business improvement area") for g, p in G("business-improvement-areas")), kind="a", tol=.00005)
    add("loud", "play", "Permits to be noisy", "noise-exemption", ((A.find(r["Address"]), r["Event/Project/Activity Name"] or r["PermitType"], r["PermitType"] + ", " + r["StartDateTime"][:10], [["Until", r["EndDateTime"][:10]], ["Where", r["LocationName"] or r["Address"].split(",")[0]]]) for r in R("noise-exemption") if r["EndDateTime"][:10] >= str(TODAY)), note="Permits that have not ended yet.")

    # ---- schools and children ----
    add("schools", "kids", "Schools", "school-locations-all-types", ((g, tc(p["NAME"]), p["SCHOOL_TYPE_DESC"], [["Board", p["BOARD_NAME"]], ["Address", p["ADDRESS_FULL"]]]) for g, p in G("school-locations-all-types")))
    def daycare():
        ins = {}
        for r in R("childcaresafe"):
            k = addr_key(*(re.match(r"\s*(\d+)\S*\s+(.*)", r["Establishment Address"]) or [None, "", ""]).groups()) if re.match(r"\s*\d+\S*\s+", r["Establishment Address"]) else None
            o = ins.get(k)
            if k and (not o or r["Inspection Date"] > o[0]): ins[k] = [r["Inspection Date"], r["Inspection Status"], set()]
            if k and r["Infraction Details"] and ins[k][0] == r["Inspection Date"]: ins[k][2].add(r["Infraction Details"])
        for g, p in G("licensed-child-care"):
            m = re.match(r"\s*(\d+)\S*\s+(.*)", p["ADDRESS"]); i = m and ins.get(addr_key(m[1], m[2]))
            yield g, tc(p["LOC_NAME"]), whole(p["TOTSPACE"]) + " spaces", [["Babies", whole(p["IGSPACE"])], ["Toddlers", whole(p["TGSPACE"])], ["Preschool", whole(p["PGSPACE"])], ["Takes fee subsidy", {"Y": "Yes", "N": "No"}.get(p["subsidy"], "")], ["In the $10-a-day plan", {"Y": "Yes", "N": "No"}.get(p["cwelcc_flag"], "")], ["Health inspection", f"{i[1]}, {i[0]}" if i else ""], ["Problems found", "; ".join(sorted(i[2])[:3]) if i else ""]]
    add("daycare", "kids", "Child care centres", "licensed-child-care", daycare(), hood=("Child care centres", "k"))
    add("earlyon", "kids", "EarlyON family drop-ins", "earlyon", ((g, p["program_name"], p["buildingName"] or p["address"], [["Drop-in hours", p["dropinHours"]], ["Address", p["address"]]]) for g, p in G("earlyon")))
    def libraries():
        v = collections.defaultdict(dict); c = collections.defaultdict(dict)
        for r in R("library-visits"): v[r["BranchCode"]][r["Year"]] = num(r["Visits"])
        for r in R("library-circulation"): c[r["BranchCode"]][r["Year"]] = num(r["Circulation"])
        tot = collections.Counter()
        for b in v.values():
            for y, n in b.items(): tot[y] += n
        ys = sorted(tot); A.figure("kids", "Library visits, " + ys[-1], round(tot[ys[-1]]), "at every branch", "library-visits", [tot[y] for y in ys])
        for r in R("library-branch-general"):
            if r["PhysicalBranch"] != "1" or not num(r["Lat"]): continue
            a, b = v.get(r["BranchCode"]), c.get(r["BranchCode"])
            yield (num(r["Long"]), num(r["Lat"])), r["BranchName"] + " library", r["Address"].split(",")[0], [["Visits in " + max(a) if a else "", f"{a[max(a)]:,.0f}" if a else ""], ["Items borrowed in " + max(b) if b else "", f"{b[max(b)]:,.0f}" if b else ""], ["Open here since", whole(r["PresentSiteYear"])], ["Size", f'{num(r["SquareFootage"]):,.0f} sq ft' if num(r["SquareFootage"]) else ""], ["Hours", r.get("Hours", "")]], r["Website"]
    add("libraries", "kids", "Libraries", "library-branch-general", libraries(), on=True)
    add("wifi", "kids", "Free city wifi", "city-of-toronto-free-public-wifi", ((g, p["public_name"], p["building_type"], [["Address", tc(p["address"])]]) for g, p in G("city-of-toronto-free-public-wifi")))

    # ---- health and help ----
    def sick():
        n = collections.defaultdict(list)
        for r in R("outbreaks"): n[tc(re.sub(r" - .*", "", r["Institution Name"])), r["Institution Address"]].append(r)
        for (k, a), v in n.items():
            now = [r for r in v if r["Active"] == "Y"]; w = sorted(now or v, key=lambda r: r["Date Outbreak Began"])[-1]
            yield A.find(a), k, "Outbreak now: " + (w["Causative Agent-1"] or w["Type of Outbreak"]) if now else f"{len(v)} this year, none now", [["Started", w["Date Outbreak Began"]], ["Outbreaks this year", len(v)], ["Setting", {"LTCH": "Long-term care home"}.get(w["Outbreak Setting"], w["Outbreak Setting"])]]
        A.figure("help", "Outbreaks right now", sum(r["Active"] == "Y" for v in n.values() for r in v), "in hospitals, care homes and retirement homes", "outbreaks")
    add("outbreaks", "help", "Outbreaks in care homes and hospitals", "outbreaks", sick())
    add("ltc", "help", "Long-term care homes", "long-term-care", ((g, tc(p["NAME"]), whole(p["BEDS"]) + " beds", [["Address", p["ADDRESS_FULL"]]]) for g, p in G("long-term-care")))
    add("retire", "help", "Retirement homes", "retirement-homes", ((g, p["NAME"], "Room for " + whole(p["CAPACITY"]) if p["CAPACITY"] else "", [["Address", p["ADDRESS_FULL"]]]) for g, p in G("retirement-homes")))
    def body():
        last = {}
        for g, p in G("bodysafe"):
            k = p["estId"] or p["estName"]; o = last.get(k)
            if not o or p["insDate"] > o[1]["insDate"]: last[k] = (g, p, set())
            last[k][2].add(p["srvType"])
        for g, p, t in last.values():
            if p["insDate"] >= str(YEAR - 3): yield g, tc(p["estName"]), ", ".join(sorted(t)[:3]) + ": " + p["insStatus"], [["Inspected", p["insDate"]], ["Address", tc(p["addrFull"])]]
    add("bodysafe", "help", "Salons, spas and tattoo shops, inspected", "bodysafe", body())
    add("cool", "help", "Places to cool off in the heat", "air-conditioned-and-cool", ((g, p["locationName"], p["locationDesc"], [["Address", p["address"]]]) for g, p in G("air-conditioned-and-cool")))
    add("centres", "help", "Community centres run by residents", "association-of-community", ((g, p["Association of Community Centre Name"], p["Address"], [["Mission", p["Mandate / Mission Statement"]], ["Hours", p["Hours"]]]) for g, p in G("association-of-community")))
    def youth():
        seen = {}
        for n in s.packs:
            if not n.startswith("wellbeing-youth"): continue
            try: rows = list(G(n))
            except Exception: continue
            kind = n[16:].replace("-", " ")
            for g, p in rows:
                k = (p.get("AGENCY_NAME"), p.get("ADDRESS_FULL") or p.get("ORGANIZATION_ADDRESS"))
                if "refugee housing" in kind or not k[0]: continue
                t = seen.setdefault(k, [g, p, []])[2]; t += [] if kind in t else [kind]
        for (a, b), (g, p, t) in seen.items(): yield g, a, cut(", ".join(t).capitalize(), 130), [["What", p.get("DESCRIPTION_SERVICE")], ["Who for", p.get("ELIGIBILITY")], ["Hours", p.get("HOURS")]]
    add("youth", "help", "Services for young people", "wellbeing-youth-mental-health", youth(), note="Twenty-odd city lists merged. Some entries are years old, so call first.")

    # ---- homes and building ----
    add("tchc", "home", "Toronto Community Housing buildings", "toronto-community-housing", ((g, p["DEV_NAME"], f'{num(p["TTL_RES_UNIT"]):.0f} homes, built {whole(p["YR_BUILT"])}', [["Rent geared to income", whole(p["RGI_UNITS"])], ["Market rent", whole(p["MRKT_UNIT"])], ["Type", p["BLD_FORM"]]]) for g, p in G("toronto-community-housing") if num(p["TTL_RES_UNIT"]) > 5), note="Buildings with more than five homes.")
    add("subsidised", "home", "Buildings with subsidised homes", "subsidized-housing", (((num(r["Longitude"]), num(r["Latitude"])), r["Building Complex Name"], r["Provider Name"], [["Type", r["Building Type"]], ["Seniors", r["Senior Building"]], ["For", r["Building Mandate1"]]], r["Provider Website"]) for r in R("subsidized-housing", "Housing.csv") if num(r["Longitude"])))
    add("affordable", "home", "New affordable housing", "upcoming-and-recently", ((g, p["Address"], p["Development Status"], [[a, whole(p[b])] for a, b in (("Affordable homes", "Net New Affordable Homes Approved Since 2020"), ("Rent-geared-to-income homes", "RGI Homes Approved Since 2020"), ("Supportive homes", "Supportive Homes Approved Since 2020"), ("Rent-controlled market homes", "Rent-Controlled Market Homes Approved Since 2020")) if num(p.get(b, ""))]) for g, p in G("upcoming-and-recently")))
    best = {}
    def coming():
        for r in R("development-pipeline"):
            at = A.find(r["Address"]); n = num(r["Proposed Residential Units"])
            if at and r["Pipeline Status"] != "Built": best[r["Address"]] = max(best.get(r["Address"], (0,)), (n, *at))
            if at: yield at, tc(r["Address"]), f'{r["Pipeline Status"]}: {n:,.0f} homes' if n else r["Pipeline Status"], [["Proposal", r["Description"]], ["Received", r["Date Received"]], ["Floor space", f'{num(r["Proposed Gross Floor Area"]):,.0f} m²']]
    add("pipeline", "home", "Building projects in the pipeline", "development-pipeline", coming(), on=True)
    units = collections.Counter()
    for n, *at in best.values():
        if n: units[A.h.at(*at)] += n
    if units: A.metric("newhomes", "home", "Homes proposed or approved", "development-pipeline", [round(units[i]) for i in A.h.ids], "k", count=True); A.figure("home", "Homes in the pipeline", round(sum(units.values())), "proposed, approved or being built", "development-pipeline")
    def flames():
        b = {}
        for g, p in G("residential-fire-inspection"):
            if p["INSPECTIONS_OPENDATE"][:4] < str(YEAR - 2): continue
            o = b.setdefault(p["PropertyAddress"], [g, p["PropertyType"], set(), 0, 0]); o[2].add(p["InspectionThread"])
            if p["VIOLATION_FIRE_CODE"]: o[3] += 1
            o[4] += p["Enforcement_Proceedings"] == "Yes"
        for a, (g, t, n, v, e) in b.items(): yield g, tc(a), f"{v} fire code violation{'s' * (v > 1)} since {YEAR - 2}" if v else f"No fire code violations since {YEAR - 2}", [["Inspections", len(n)], ["Type", t], ["Led to enforcement", e or ""]]
    add("firecode", "home", "Fire code inspections of apartments", "residential-fire-inspection", flames(), note="Apartment buildings. A violation can be as small as a missing form.")
    add("heritage", "home", "Possible heritage buildings", "properties-requiring", ((pt(json.loads(r["geometry"])), tc(r["ADDRESS"]), r["STATUS"], [["Why", r["DETAILS"]]]) for r in R("properties-requiring") if r["geometry"]))
    add("demolish", "home", "Rentals to be knocked down", "demolition-and-replacement", ((A.find(r["IBMS Address"]), tc(r["IBMS Address"]), f'{r["Total Rental Homes for Demolition"]} rental homes to go, {r["Total Rental Homes Replaced"] or 0} replaced', [["Approved", r["City Council Approval Date"]], ["Affordable ones lost", r["Affordable Rental Homes for Demolition"]]]) for r in R("demolition-and-replacement")))
    add("cityowned", "home", "City-owned and leased buildings", "real-estate-asset", ((g, tc(p["Building Description"]), p["Building Type"], [["Built", whole(p["Year Built"])], ["Size", f'{num(p["Gross Floor Area (M2)"]):,.0f} m²' if num(p["Gross Floor Area (M2)"]) else ""], ["Run by", p["Management"]], ["Address", tc(p["Address"])]]) for g, p in G("real-estate-asset", "building")))
    add("toc", "home", "Towers planned on transit", "transit-oriented", ((g, p["STATION_NAME"], p["TRANSIT_LINE"] + ", " + p["ACTIVE"].lower(), []) for g, p in G("transit-oriented")))
    add("sites", "home", "Industrial and office land for sale or lease", "toronto-signature", ((g, p["site_name"], p["statement"], [["Price", p["asking_price"]], ["Land", p["total_site_area_acres"]], ["Space", p["sq_ft_available"]]]) for g, p in G("toronto-signature")))
    add("secondary", "home", "Areas with their own plan", "secondary-plans", ((g, tc(p["SECONDARY_PLAN_NAME"]), "Secondary plan") for g, p in G("secondary-plans")), kind="a", tol=.0001)
    add("benefits", "home", "Money builders paid for the area", "section-37", ((A.find(r["Location"]), r["Location"], "$" + f'{num(r["Monetary Value"]):,.0f}' if num(r["Monetary Value"]) else "Paid in kind", [["Date", day(r["Council/OMB Date"])], ["For", r["Community Benefits"]]]) for r in R("section-37")), note="Section 37 deals: a taller building in return for something local.")
    def rentals():
        n = collections.Counter()
        for r in R("short-term-rentals-reg"):
            a = A.find(r["address"])
            if a: n[A.h.at(*a)] += 1
        A.metric("airbnb", "home", "Registered short-term rentals", "short-term-rentals-reg", [n[i] for i in A.h.ids], "k", count=True)
        n = collections.Counter(); t = 0
        for r in R("multi-tenant-house"):
            a = A.find(r["SiteAddress"])
            if a and r["Status"] == "Active": n[A.h.at(*a)] += 1
        A.metric("rooming", "home", "Licensed rooming houses", "multi-tenant-house", [n[i] for i in A.h.ids], "k", count=True)
    attempt(rentals)
    def variances():
        n = collections.Counter(); yes = collections.Counter()
        for r in R("committee-of-adjustment"):
            if r["IN_DATE"][:4] < str(YEAR - 3): continue
            a = A.by_key.get(addr_key(r["STREET_NUM"], " ".join((r["STREET_NAME"], r["STREET_TYPE"], r["STREET_DIRECTION"]))))
            if a: n[A.h.at(*a)] += 1
        A.metric("variance", "home", "Requests to bend building rules", "committee-of-adjustment", [n[i] for i in A.h.ids], "k", count=True, note="Committee of Adjustment files, last three years.")
    attempt(variances)
    def complaints():
        kind = {r["INVESTIGATION_ID"]: r["INVESTIGATION_TYPE"].strip() for r in R("municipal-licensing-and-standards-investigation", "Investigations")}; n = collections.defaultdict(collections.Counter); done = set()
        for r in R("municipal-licensing-and-standards-investigation", "Addresses"):
            i = r["INVESTIGATION_ID"]; k = kind.get(i)
            if not k or i in done: continue
            done.add(i); a = A.by_key.get(addr_key(r["PROPHOUSE"], " ".join((r["PROPSTREET"], r["PROPSTREETTYPE"], r["PROPSTREETDIRECTION"]))))
            if a: n[k][A.h.at(*a)] += 1
        for k, m, t in (("Property Standards", "repairs", "Property standards cases"), ("Waste", "waste", "Garbage complaints"), ("Adequate Heat", "noheat", "No-heat complaints"), ("Long Grass and Weeds", "weeds", "Long grass complaints"), ("Graffiti", "graffiti", "Graffiti cases")):
            if n[k]: A.metric(m, "home", t, "municipal-licensing-and-standards-investigation", [n[k][i] for i in A.h.ids], "k", count=True)
        n = collections.Counter()
        for g, p in G("residential-health"): n[A.h.at(*pt(g))] += 1
        A.metric("mould", "home", "Home health hazard cases", "residential-health", [n[i] for i in A.h.ids], "k", count=True)
    attempt(complaints)
    SHOPS = {"EATING OR DRINKING ESTABLISHMENT": "Restaurant or bar", "TAKE-OUT OR RETAIL FOOD ESTABLISHMENT": "Take-out or food shop", "PUBLIC GARAGE": "Garage", "PERSONAL SERVICES SETTINGS": "Salon or spa", "LAUNDRY PREMISES": "Laundry", "HOLISTIC CENTRE": "Holistic centre", "SECOND-HAND SHOP": "Second-hand shop", "VAPOUR PRODUCT RETAILER": "Vape shop", "ENTERTAINMENT PLACE OF ASSEMBLY": "Entertainment venue", "AMUSEMENT ESTABLISHMENT": "Arcade or amusement", "PRECIOUS METAL SHOP": "Jeweller or gold buyer", "SMOKE SHOP": "Smoke shop", "DRIVE-SELF RENTAL OWNER": "Car rental", "PET SHOP": "Pet shop", "PAYDAY LOAN": "Payday lender", "BODY RUB PARLOUR": "Body rub parlour", "THEATRE": "Theatre", "BILLIARD HALL": "Pool hall", "NIGHTCLUB": "Nightclub", "ENTERTAINMENT ESTABLISHMENT/NIGHTCLUB": "Nightclub"}
    def shops():
        for r in R("municipal-licensing-and-standards-business"):
            k = SHOPS.get(r["Category"])
            if k and not r["Cancel Date"] and r["Operating Name"]: yield A.find(r["Licence Address Line 1"]), tc(r["Operating Name"]), k, [["Licensed since", day(r["Issued"])]]
    add("shops", "play", "Licensed shops, bars and restaurants", "municipal-licensing-and-standards-business", shops(), heavy=True, hood=("Licensed shops and restaurants", "k"), note="Trading names only.")

    # ---- pipes, power and pollution ----
    def chem():
        f = {}
        for r in R("chemical-tracking", "Chemtrac Data 20"):
            o = f.setdefault(r["FACILITY_ID"], [r, []]); a = num(r["REL_AIR"])
            if r["CHEMICAL_NAME"] and a: o[1].append((a, r["CHEMICAL_NAME"]))
        for r, c in f.values():
            c.sort(reverse=True); yield (num(r["FA_LON"]), num(r["FA_LAT"])), r["FACILITY_NAME"], r["NAICS_CODE_6_DESC_ENG"], [["Put into the air in a year", "; ".join(f"{n} {a:,.0f} kg" for a, n in c[:5])], ["Address", r["FA_ADDRESS_GIVEN"]]]
    add("chemicals", "pipe", "Businesses that report chemicals", "chemical-tracking", chem(), note="Amounts are what each business reported to the city itself.", on=True)
    add("bigmains", "pipe", "Big water mains", "watermains", ((g, f'{num(p["Watermain Diameter"]):,.0f} mm water main', tc(p["Watermain Location Description"]), [["Laid", whole(p["Watermain Construction Year"])], ["Made of", p["Watermain Material"]]]) for g, p in G("watermains", "Transmission")), kind="l")
    age = collections.defaultdict(list)
    MAT = {"CI": "cast iron", "DI": "ductile iron", "DIP": "ductile iron", "PVC": "PVC", "AC": "asbestos cement", "CU": "copper", "CICL": "lined cast iron", "DICL": "lined ductile iron", "PE": "polyethylene", "CPP": "concrete"}
    def mains():
        for g, p in G("watermains", "Distribution"):
            y = int(num(p["Watermain Construction Year"])); x = pt(g)
            if y > 1800: age[A.h.at(*x)].append((y, num(p["Watermain Measured Length"])))
            yield g, f'{num(p["Watermain Diameter"]):,.0f} mm water main' + (f", laid {y}" if y > 1800 else ""), tc(p["Watermain Location Description"]), [["Made of", MAT.get(p["Watermain Material"], p["Watermain Material"])]]
    add("mains", "pipe", "Water mains under the street", "watermains", mains(), kind="l", heavy=True, tol=.00003)
    if age: A.metric("mainage", "pipe", "Average year water mains were laid", "watermains", [round(sum(y * l for y, l in v) / sum(l for _, l in v)) if (v := age.get(i)) and sum(l for _, l in v) else None for i in A.h.ids], unit="year")
    add("outfalls", "pipe", "Where sewers empty out", "sewer-outfalls", ((g, p["Sewer Outfall Flow Type"] + " sewer outfall", "") for g, p in G("sewer-outfalls")))
    add("solar", "pipe", "City solar and green power", "renewable-energy", ((g, p["BUILDING_NAME"], p["TYPE_INSTALL"], [["Size", p["SIZE_INSTALL"] + " kW" if p["SIZE_INSTALL"] else ""], ["Put in", p["YEAR_INSTALL"]]]) for g, p in G("renewable-energy")))
    add("greenroofs", "pipe", "Green roofs", "building-permits-green", ((A.find(" ".join((r["STREET_NUM"], r["STREET_NAME"], r["STREET_TYPE"], r["STREET_DIRECTION"]))), tc(" ".join((r["STREET_NUM"], r["STREET_NAME"], r["STREET_TYPE"], r["STREET_DIRECTION"]))), f'{num(r["GREEN_ROOF_AREA"]):,.0f} m² of green roof', [["Permit", r["STATUS"]], ["Finished", r["COMPLETED_DATE"]]]) for r in R("building-permits-green") if num(r["GREEN_ROOF_AREA"]) > 20))
    add("greenstreets", "pipe", "Streets that soak up rain", "green-streets", ((g, p["Common Name"], p["Green Infrastructure Type"], [["About", p["Description"]]]) for g, p in G("green-streets")))
    add("flooding", "pipe", "Basement flooding study areas", "basement-flooding-study", ((g, "Study area " + p["Asset Identification"], "Basement flooding protection") for g, p in G("basement-flooding-study")), kind="a", tol=.00015)
    add("digs", "pipe", "Permits to dig up the road", "utility-cut", ((A.by_id.get(r["GEO_ID"]) or A.find(r["DISPLAY_DESC"]), tc(r["INSTALLATION_TYPE_DESC"]), cut(tc(re.sub(r"[\[(].*", "", r["DISPLAY_DESC"])), 90), [["From", r["PROPOSED_FROM_DATE"]], ["To", r["PROPOSED_TO_DATE"]], ["Who", r["CLIENT_NAME"] if re.search(r"toronto|hydro|bell|rogers|enbridge|telus|metrolinx|ttc|beanfield|zayo|\binc|ltd|limited|corp|city", r["CLIENT_NAME"], re.I) else ""]]) for r in R("utility-cut") if r["PROPOSED_FROM_DATE"] <= str(TODAY) <= r["PROPOSED_TO_DATE"]), note="Permits open today.")

    # ---- city hall and boundaries ----
    add("wards", "hall", "Wards and their councillors", "wards-and-elected", ((g, p["AREA_NAME"], "Councillor " + p["COUNCILLOR"], [["Ward", whole(p["WARD_NUMBER"])]], p["URL_LINK"]) for g, p in G("wards-and-elected")), kind="a", tol=.0001)
    add("nias", "hall", "Neighbourhood improvement areas", "neighbourhood-improvement", ((g, p["AREA_NAME"], "Picked by the city for extra help") for g, p in G("neighbourhood-improvement")), kind="a", tol=.0001)
    add("oldcities", "hall", "The six old cities", "former-municipality", ((g, tc(p["AREA_NAME"]), "Its own city until 1998") for g, p in G("former-municipality")), kind="a", tol=.0002)
    add("divisions", "hall", "Police divisions", "tps-police-divisions", ((g, "Division " + p["AREA_NAME"], "Toronto Police") for g, p in G("tps-police-divisions", "4326") if num(p["AREA_NAME"])), kind="a", tol=.0001)
    add("fireareas", "hall", "Fire station areas", "toronto-fire-services-run", ((g, "Station " + p["AREA_NAME"], "First to go when someone calls from here") for g, p in G("toronto-fire-services-run")), kind="a", tol=.0001)
    add("councils", "hall", "Community councils", "community-council", ((g, p["AREA_NAME"], "Decides local matters") for g, p in G("community-council")), kind="a", tol=.0002)
    add("dropbox", "hall", "Clothing drop boxes", "clothing-drop", ((g, "Clothing drop box", tc(p["Permit_Holder"])) for g, p in G("clothing-drop")))
    for k, t, pack in (("benches", "Benches", "street-furniture-bench"), ("shelters", "Transit shelters", "street-furniture-transit"), ("bins", "Litter bins", "street-furniture-litter")):
        add(k, "hall", t, pack, ((g, t[:-1] if k != "benches" else "Bench", p["FRONTINGSTREET"]) for g, p in G(pack)), heavy=True)

    # ---- the census, by neighbourhood ----
    def census():
        f = s.file("neighbourhood-profiles", "XLSX", "2021-158")[1]; w = openpyxl.load_workbook(f, read_only=True).worksheets[0]; T = [list(r) for r in w.iter_rows(values_only=True)]
        ids = [int(v) for v in T[1][1:]]; at = {i: n + 1 for n, i in enumerate(ids)}
        def row(start, after=0): return next(i for i in range(after, len(T)) if str(T[i][0]).strip().startswith(start))
        def get(i): return [(lambda v: v if isinstance(v, (int, float)) else None)(T[i][at[h]]) if h in at else None for h in A.h.ids]
        def share(top, total): return [round(a / b * 100, 1) if a is not None and b else None for a, b in zip(get(top), get(total))]
        put = lambda k, g, t, v, unit="%", note="": A.metric(k, g, t, "neighbourhood-profiles", v, unit=unit, note=note, when="2021 census")
        put("income", "people", "Typical household income", get(row("Median total income of household in 2020")), "$", "Before tax, for 2020, a year when pandemic benefits lifted low incomes.")
        put("lowincome", "people", "People in low income", get(row("Prevalence of low income based on the Low-income measure, after tax")), "%", "Low-income measure after tax, 2020.")
        put("age", "people", "Average age", get(row("Average age of the population")), "years")
        t = row("Total - Distribution (%)"); put("kidshare", "people", "Children under 15", get(row("0 to 14", t))); put("oldshare", "people", "People 65 and over", get(row("65 years and over", t)))
        t = row("Total - Persons in private households"); put("alone", "people", "People living alone", share(row("Living alone", t), t))
        t = row("Total - Private households by tenure"); put("renters", "people", "Households that rent", share(row("Renter", t), t))
        t = row("Total - Occupied private dwellings by condominium"); put("condos", "people", "Homes that are condos", share(row("Condominium", t), t))
        t = row("Total - Occupied private dwellings by structural type"); put("towers", "people", "Homes in tall apartment buildings", share(row("Apartment in a building that has five", t), t)); put("houses", "people", "Homes that are detached houses", share(row("Single-detached", t), t))
        put("rent", "people", "Typical rent", get(row("Median monthly shelter costs for rented dwellings")), "$", "A month, with utilities, for people already living there. New leases cost more.")
        put("homeprice", "people", "Typical home value", get(row("Median value of dwellings")), "$", "What owners thought their home was worth in 2021.")
        put("rentpain", "people", "Renters paying over 30% of income", get(row("% of tenant households spending 30%")))
        t = row("Total - Private households by housing suitability"); put("crowded", "people", "Crowded homes", share(row("Not suitable", t), t))
        t = row("Total - Immigrant status"); put("immigrants", "people", "Immigrants", share(row("Immigrants", t), t))
        t = row("Total - Highest certificate, diploma or degree for the population aged 25"); put("degree", "people", "Bachelor's degree or more, ages 25 to 64", share(row("Bachelor", t), t))
        put("jobless", "people", "Unemployment, May 2021", get(row("Unemployment rate")), "%", "Taken during a pandemic lockdown, so far above normal.")
        t = row("Total - Main mode of commuting"); put("transit", "people", "Commute by transit", share(row("Public transit", t), t)); put("drive", "people", "Commute by car", share(row("Car, truck or van", t), t)); put("walk", "people", "Walk to work", share(row("Walked", t), t)); put("cycle", "people", "Bike to work", share(row("Bicycle", t), t))
        print("census rows done", flush=True)
    attempt(census)

    # ---- figures for the whole city ----
    def dash():
        want = {"Average Home Price (City of Toronto)": ("home", "Average home price"), "Number of Home Sales (City of Toronto)": ("home", "Homes sold in a month"), "Unemployment Rate (Toronto Residents)": ("money", "Unemployment"), "Employed City of Toronto Residents (000's)": ("money", "Residents with a job, thousands"), "Number of Consumer Bankruptcies for the City of Toronto": ("money", "Personal bankruptcies"), "Number of Business Bankruptcies for the City of Toronto": ("money", "Business bankruptcies"), "Percentage of Vacant Office Space": ("money", "Empty office space"), "Percentage of Vacant Industrial Space": ("money", "Empty industrial space"), "Retail Sales - Toronto CMA (CAD)": ("money", "Retail sales, thousands"), "Residential Mortgages in Arrears 90 days or More for the Toronto CMA (%)": ("home", "Mortgages three months behind"), "Food Bank Usage": ("help", "Food bank visits"), "TTC Average Weekday Ridership": ("move", "TTC rides on a weekday"), "TTC Monthly Ridership": ("move", "TTC rides in a month"), "Size of Waiting List for Social Housing (Total Number)": ("home", "Waiting for social housing"), "Number of Children on Wait list for a Child Care Fee Subsidy": ("kids", "Children waiting for a child care subsidy"), "Number of Licensed Child Care Spaces (Centre Based)": ("kids", "Child care spaces"), "Revenue from Land Transfer Tax": ("money", "Land transfer tax collected"), "Construction Value of Building Permits Issued (All Types)": None, "Shelter & Overnight Services Use - Singles (Average Individuals Per Night)": ("help", "Single people in shelters a night"), "Shelter & Overnight Services Use - Families (Average Individuals Per Night)": ("help", "Family members in shelters a night"), "Number of New Business Licences Issued": ("money", "New business licences")}
        M = "January February March April May June July August September October November December".split(); h = collections.defaultdict(dict)
        for r in R("toronto-s-dashboard", "metrics"):
            if want.get(r["measure_name"]) and r["measure_value"] and r["interval_type"] in "mq": h[r["measure_name"]][(int(r["year"]), int(r["period_number_in_year"]))] = (num(r["measure_value"]), r["value_type"], r["interval_type"])
        for m, v in h.items():
            ks = sorted(v); x, t, i = v[ks[-1]]; when = f"{M[ks[-1][1] - 1]} {ks[-1][0]}" if i == "m" else f"Quarter {ks[-1][1]}, {ks[-1][0]}"
            f = 100 if t == "p" else 1; A.figure(want[m][0], want[m][1], round(x * f, 2 if t == "p" else 0), when, "toronto-s-dashboard", [v[k][0] * f for k in ks[-48:]], {"p": "%", "c": "$"}.get(t, ""))
    attempt(dash)
    def ferry():
        n = collections.Counter()
        for r in R("toronto-island-ferry"): n[r["Timestamp"][:7]] += num(r["Redemption Count"])
        ms = sorted(n)[:-1][-36:]; y = collections.Counter(); [y.update({m[:4]: v}) for m, v in n.items()]
        A.figure("move", f"Island ferry trips, {YEAR}", round(y[str(YEAR)]), f"{y[str(YEAR - 1)]:,.0f} the year before", "toronto-island-ferry", [n[m] for m in ms])
    attempt(ferry)
    def uber():
        n = collections.Counter(); d = collections.Counter(); fare = {}
        for r in R("private-transportation-companies-summary", "summary"): n[r["dt"][:7]] += num(r["reported_trips_started"]); d[r["dt"][:7]] += 1; fare[r["dt"]] = num(r["fare_avg"])
        ms = [m for m in sorted(n) if d[m] > 26]; m = ms[-1]; A.figure("move", "Uber and Lyft trips a day", round(n[m] / d[m]), m + f", average fare ${sum(v for k, v in fare.items() if k[:7] == m) / d[m]:.2f}", "private-transportation-companies-summary", [n[k] / d[k] for k in ms])
    attempt(uber)
    def beds():
        n = collections.Counter(); c = collections.Counter()
        for r in R("daily-shelter", str(YEAR) if any(str(YEAR) in x["name"] for x in s.packs["daily-shelter-overnight-service-occupancy-capacity"]["resources"]) else ""): n[r["OCCUPANCY_DATE"][:10]] += num(r["SERVICE_USER_COUNT"])
        ds = sorted(n); A.figure("help", "People in shelters last night", round(n[ds[-1]]), ds[-1], "daily-shelter", [n[d] for d in ds[::7]])
    attempt(beds)
    def pets():
        n = collections.defaultdict(collections.Counter)
        for r in R("licensed-dog-and-cat"): n[r["ANIMAL_TYPE"], r["Year"]][r["ANIMAL_NAME"]] += num(r["AnimalCnt"])
        for a in ("DOG", "CAT"):
            y = max(b for t, b in n if t == a); t = n[a, y].most_common(4); A.figure("fun", f"Top {a.lower()} name", tc(t[0][0]), f"{t[0][1]:.0f} licensed in {y}. Then " + ", ".join(tc(x) for x, _ in t[1:]), "licensed-dog-and-cat")
        b = collections.Counter(); y = max(r["Year"] for r in R("licensed-dogs-and-cats"))
        for r in R("licensed-dogs-and-cats"):
            if r["Year"] == y and r["ANIMAL_TYPE"] == "DOG": b[r["PRIMARY_BREED"]] += 1
        A.figure("fun", "Most common dog breed", tc(b.most_common(1)[0][0]).replace("Retr", "Retriever"), f"{b.most_common(1)[0][1]:,} of {sum(b.values()):,} licensed dogs in {y}", "licensed-dogs-and-cats")
        w = collections.Counter(); yrs = collections.Counter()
        for r in R("toronto-animal-services"): w[r["SR Type"], r["Activity Year"]] += 1
        for k, t in (("INJURED WILDLIFE", "Calls about hurt wild animals"), ("COYOT RESPONSE", "Calls about coyotes")):
            ys = sorted(y for q, y in w if q == k); A.figure("fun", t + ", " + ys[-2], w[k, ys[-2]], "to city animal services", "toronto-animal-services", [w[k, y] for y in ys[:-1]])
    attempt(pets)
    def life():
        for pack, col, t in (("marriage-licence", "MARRIAGE_LICENSES", "Marriage licences"), ("death-registry", "DEATH_LICENSES", "Deaths registered")):
            n = collections.Counter()
            for r in R(pack): n[r["TIME_PERIOD"][:7]] += num(r[col])
            ms = sorted(n); y = collections.Counter(); [y.update({m[:4]: v}) for m, v in n.items()]; last = str(YEAR - 1)
            A.figure("fun" if "marr" in pack else "help", f"{t}, {last}", round(y[last]), f"{y[str(YEAR - 2)]:,.0f} the year before", pack, [y[k] for k in sorted(y) if k <= last])
    attempt(life)
    def climate():
        r = [x for x in R("current-and-future")]; hot = [(x["Climate Scenario"], x["Time Horizon"], x["Distribution"], num(x["DAYS_ABOVE_30C"]), num(x["DAYS_BELOW_MINUS_10C"])) for x in r if x["DAYS_ABOVE_30C"] and x["DAYS_ABOVE_30C"][0].isdigit()]; A.climate = hot; print(hot[:12])
    attempt(climate)

    cells = 0
    for c, v in A.cells.items(): A.dump(f"c/{c}.json", v); cells += 1
    A.dump("index.json", {"made": str(TODAY), "groups": GROUPS, "sets": A.sets, "hoods": A.h.ids, "km2": [round(h[6], 3) for h in A.h.list], "metrics": A.metrics, "figures": A.numbers, "cells": sorted(A.cells), "failed": A.failed})
    print(len(A.sets), "sets", len(A.metrics), "neighbourhood figures", len(A.numbers), "city figures", cells, "cells; failed:", A.failed)
    if len(A.sets) < 70: raise SystemExit("too many datasets failed, keeping last week's files")

if __name__ == "__main__":
    if len(sys.argv) > 2: build(sys.argv[1], sys.argv[2])
    else:
        with tempfile.TemporaryDirectory() as t: build(sys.argv[1], t)
