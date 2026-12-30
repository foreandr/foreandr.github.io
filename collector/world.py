"""The World Bank's whole catalogue, two centuries of incomes, and world map layers, for Sentience.
Usage: python collector/world.py OUT_FOLDER [DOWNLOAD_FOLDER]"""
import collections, csv, io, json, re, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); csv.field_size_limit(10**9)
from pack import table, points
OUT = Path(sys.argv[1]); RAW = Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp()); (OUT / "w").mkdir(parents=True, exist_ok=True); (OUT / "p").mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 foreandr.github.io data build"}
def get(name, url):
    f = RAW / name
    if not f.exists():
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r: f.write_bytes(r.read()); break
            except Exception:
                if i == 2: raise
                time.sleep(15)
    return f
C = [c for c in json.loads(get("wbc.json", "https://api.worldbank.org/v2/country?format=json&per_page=400").read_text())[1] if c["region"]["value"] != "Aggregates"]
two = {c["id"]: c["iso2Code"] for c in C}
z = zipfile.ZipFile(get("wdi.zip", "https://databank.worldbank.org/data/download/WDI_CSV.zip"))
meta = {r["Series Code"]: r for r in csv.DictReader(io.TextIOWrapper(z.open("WDISeries.csv"), "utf-8-sig"))}
D = collections.defaultdict(dict); r = csv.reader(io.TextIOWrapper(z.open("WDICSV.csv"), "utf-8-sig")); h = next(r); Y = [int(y) for y in h[4:] if y.strip().isdigit()]; title = {}
for x in r:
    if x[1] in two:
        v = [float(a) if a else None for a in x[4:4 + len(Y)]]
        if any(a is not None for a in v): D[x[3]][two[x[1]]] = v; title[x[3]] = x[2]
T = {"Economic Policy & Debt": "Economy", "Health": "Health", "Social Protection & Labor": "Work", "Education": "Education", "Private Sector & Trade": "Business and trade", "Environment": "Environment and energy", "Public Sector": "Government", "Financial Sector": "Money and banks", "Infrastructure": "Transport and internet", "Trade": "Business and trade", "Poverty": "Poverty", "Gender": "Women", "Policy & institutions": "Government"}
cat = []; size = 0
def add(code, name, topic, y0, rows, src):
    global size
    n = len(next(iter(rows.values()))); b = table(y0, n, rows); (OUT / "w" / f"{code}.bin").write_bytes(b); size += len(b)
    cat.append([code, name, topic, y0, y0 + n - 1, len(rows)] + ([src] if src else []))
for c, rows in D.items():
    if len(rows) < 25: continue
    lo = min(i for v in rows.values() for i, a in enumerate(v) if a is not None); hi = max(i for v in rows.values() for i, a in enumerate(v) if a is not None)
    topic = meta.get(c, {}).get("Topic", ""); add(c, title[c], "Women" if re.search(r"female|women|gender|maternal", title[c], re.I) and "Health" not in topic else T.get(topic.split(":")[0], "Everything else"), Y[lo], {k: v[lo:hi + 1] for k, v in rows.items()}, "")
for code, name, col, url in [("MAD.PC", "GDP per person since 1950 (2011 US$)", "gdp_per_capita", "gdp-per-capita-maddison-project-database"), ("MAD.GDP", "GDP since 1950 (2011 US$)", "gdp", "gdp-maddison-project-database")]:
    v = collections.defaultdict(dict)
    for x in csv.DictReader(open(get(f"mad-{'pc' if col != 'gdp' else 'tot'}.csv", f"https://ourworldindata.org/grapher/{url}.csv?v=1&csvType=full&useColumnShortNames=true"), encoding="utf-8")):
        if x["code"] in two and x[col] and int(x["year"]) >= 1950: v[two[x["code"]]][int(x["year"])] = float(x[col])
    y1 = max(max(a) for a in v.values()); add(code, name, "Economy", 1950, {c: [a.get(y) for y in range(1950, y1 + 1)] for c, a in v.items()}, "mad")
cat.sort(key=lambda x: x[1]); old = sum(1 for _ in cat); (OUT / "catalogue.json").write_text(json.dumps({"made": time.strftime("%Y-%m-%d"), "income": {c["iso2Code"]: c["incomeLevel"]["id"][0] for c in C}, "region": {c["iso2Code"]: c["region"]["value"].strip() for c in C}, "list": cat}, ensure_ascii=False, separators=(",", ":")))
print(len(cat), "indicators,", size, "bytes,", sum(sum(a is not None for a in v) for r in D.values() for v in r.values()), "figures", flush=True)

# ---- places ----
layers = []
def morton(p):
    x, y, o = int((p[0] + 180) * 90), int((p[1] + 90) * 90), 0
    for i in range(16): o |= (x >> i & 1) << 2 * i | (y >> i & 1) << 2 * i + 1
    return o
def layer(k, rows, **m):
    """rows: lon, lat, name, size, detail"""
    rows = sorted(rows, key=morton); clean = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()
    b = points([[round(r[0] * 1000) for r in rows], [round(r[1] * 1000) for r in rows], [round(r[3] or 0) for r in rows], [clean(r[2]) for r in rows], [clean(r[4]) for r in rows]]); (OUT / "p" / f"{k}.bin").write_bytes(b); layers.append({"k": k, "c": len(rows), "b": len(b), **m}); print(k, len(rows), len(b), flush=True)
def attempt(f):
    try: f()
    except Exception as e: print("FAILED", f.__name__, repr(e)[:200], flush=True)
def plants():
    n = {"Solar": "Solar", "Wind": "Wind", "Hydro": "Hydro", "Gas": "Gas", "Coal": "Coal", "Oil": "Oil", "Nuclear": "Nuclear"}
    R = list(csv.DictReader(open(get("plants.csv", "https://raw.githubusercontent.com/wri/global-power-plant-database/master/output_database/global_power_plant_database.csv"), encoding="utf-8")))
    layer("power", [(float(r["longitude"]), float(r["latitude"]), r["name"], float(r["capacity_mw"]), n.get(r["primary_fuel"], "Other")) for r in R if float(r["capacity_mw"]) >= 25], n="Power plants", u="MW", s="World Resources Institute, Global Power Plant Database", l="https://datasets.wri.org/datasets/global-power-plant-database", w="Last updated in 2021, 25 megawatts and up.")
def air():
    R = csv.DictReader(open(get("airports.csv", "https://davidmegginson.github.io/ourairports-data/airports.csv"), encoding="utf-8")); layer("airports", [(float(r["longitude_deg"]), float(r["latitude_deg"]), r["name"], 3 if r["type"] == "large_airport" else 1, " ".join(filter(None, [r["iata_code"], r["municipality"]]))) for r in R if r["scheduled_service"] == "yes" and r["type"] in ("large_airport", "medium_airport")], n="Airports", u="", s="OurAirports", l="https://ourairports.com/", w="Airports with airline service.")
def volcanoes():
    j = json.loads(get("volc.json", "https://webservices.volcano.si.edu/geoserver/GVP-VOTW/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=GVP-VOTW:Smithsonian_VOTW_Holocene_Volcanoes&outputFormat=application%2Fjson").read_text())
    layer("volcanoes", [(*f["geometry"]["coordinates"][:2], f["properties"]["Volcano_Name"], (f["properties"]["Last_Eruption_Year"] or -99999), f["properties"]["Primary_Volcano_Type"]) for f in j["features"]], n="Volcanoes", u="last", s="Smithsonian Global Volcanism Program", l="https://volcano.si.edu/", w="Active in the last 12,000 years.")
def quakes():
    rows = []
    for a, b in [(1900, 1960), (1960, 1980), (1980, 2000), (2000, 2012), (2012, 2100)]:
        for r in csv.DictReader(open(get(f"q{a}.csv", f"https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime={a}-01-01&endtime={b}-01-01&minmagnitude=6"), encoding="utf-8")): rows.append((float(r["longitude"]), float(r["latitude"]), r["place"], float(r["mag"]) * 10, r["time"][:10]))
    layer("bigquakes", rows, n="Big earthquakes since 1900", u="M", s="US Geological Survey", l="https://earthquake.usgs.gov/", w="Magnitude 6 and up. Early years miss some.")
def heritage():
    rows = []; o = 0
    while True:
        j = json.loads(get(f"unesco{o}.json", f"https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/records?limit=100&offset={o}").read_text()); 
        for r in j["results"]:
            c = ((r.get("coordinates") or {}).get("geometry") or {}).get("coordinates") or []
            while c and isinstance(c[0], list): c = c[0]
            if len(c) == 2: rows.append((c[0], c[1], re.sub("<.*?>", "", r["name_en"] or ""), int(str(r.get("date_inscribed") or 0)[:4]), r.get("category") or ""))
        o += 100
        if o >= j["total_count"]: break
    layer("heritage", rows, n="World Heritage Sites", u="listed", s="UNESCO", l="https://whc.unesco.org/", w="")
def ports():
    j = json.loads(get("ports.json", "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_ports.geojson").read_text()); layer("ports", [(*f["geometry"]["coordinates"][:2], f["properties"]["name"], 9 - (f["properties"].get("scalerank") or 5), "Port") for f in j["features"]], n="Sea ports", u="", s="Natural Earth", l="https://www.naturalearthdata.com/", w="")
def minerals():
    import geopandas
    f = get("crit.zip", "https://www.sciencebase.gov/catalog/file/get/594d3c8ee4b062508e39b332?name=PP1802_CritMin_Shapefiles.zip"); z = zipfile.ZipFile(f); d = RAW / "crit"; z.extractall(d); rows = []; seen = set()
    for p in d.rglob("*.shp"):
        g = geopandas.read_file(p)
        if g.crs: g = g.to_crs(4326)
        cols = {c.upper(): c for c in g.columns}
        for _, r in g.iterrows():
            if r.geometry is None: continue
            c = r.geometry.representative_point(); what = r[cols["CRITICAL_M"]] if "CRITICAL_M" in cols else ""; n = r[cols["DEPOSIT_NA"]] if "DEPOSIT_NA" in cols else ""; k = (round(c.x, 2), round(c.y, 2), what)
            if k not in seen: seen.add(k); rows.append((c.x, c.y, n, 1, what))
        print(p.name, len(g), list(g.columns)[:14])
    layer("minerals", rows, n="Critical mineral deposits", u="", s="US Geological Survey, Professional Paper 1802", l="https://doi.org/10.5066/F7GH9GQR", w="A selection of important mines and deposits of 22 minerals, not all of them.")
def cables():
    j = json.loads(get("cables.json", "https://www.submarinecablemap.com/api/v3/cable/cable-geo.json").read_text()); print("cables", len(j["features"]))
for f in (plants, air, volcanoes, quakes, heritage, ports, minerals): attempt(f)
(OUT / "layers.json").write_text(json.dumps(layers, ensure_ascii=False, separators=(",", ":")))
