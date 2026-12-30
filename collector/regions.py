"""Figures for provinces and regions in every country, for Sentience.

Three sources, best first: the OECD regional database (the EU, Japan, Mexico, Turkey, Brazil and
others, with years of history), DHS health surveys (about 90 countries in Africa, Asia and Latin
America) and Wikidata (population and area nearly everywhere). Map shapes are Natural Earth's, so each
source's own regions are matched to those: by overlap where the source publishes shapes, by name if not.
Writes OUT/r/<country>.json (history) and OUT/regions.json (newest figure for every region at once).
Usage: python collector/regions.py OUT_FOLDER [DOWNLOAD_FOLDER]
"""
import collections, csv, json, re, sys, tempfile, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path
from shapely.geometry import shape
from shapely.strtree import STRtree

HERE = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); RAW = Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp()); (OUT / "r").mkdir(parents=True, exist_ok=True); RAW.mkdir(exist_ok=True)
UA = {"User-Agent": "foreandr.github.io data build"}
# key: name, unit, which way is good (0 when it is a matter of opinion), source
M = {
 "gdp": ("Economic output per person", "$", 1, "oecd"), "jobless": ("Unemployment", "%", -1, "oecd"), "life": ("Life expectancy", "years", 1, "oecd"),
 "density": ("People per square km", "", 0, "oecd"), "degree": ("Adults with a degree", "%", 1, "oecd"), "homicide": ("Homicides per 100,000", "", -1, "oecd"),
 "roads": ("Road deaths per 100,000", "", -1, "oecd"), "cartheft": ("Vehicle thefts per 100,000", "", -1, "oecd"), "doctors": ("Doctors per 1,000", "", 1, "oecd"),
 "beds": ("Hospital beds per 1,000", "", 0, "oecd"), "births": ("Births per woman", "", 0, "oecd"), "income": ("Income per person after tax", "$", 1, "oecd"),
 "broadband": ("Homes with broadband", "%", 1, "oecd"), "vote": ("Voter turnout", "%", 1, "oecd"), "cars": ("Cars per 1,000", "", 0, "oecd"), "rooms": ("Rooms per person", "", 1, "oecd"),
 "litf": ("Women who can read", "%", 1, "dhs"), "power": ("Homes with electricity", "%", 1, "dhs"), "stunt": ("Children stunted by hunger", "%", -1, "dhs"),
 "u5": ("Child deaths per 1,000 births", "", -1, "dhs"), "vax": ("Toddlers fully vaccinated", "%", 1, "dhs"), "water": ("People with improved water", "%", 1, "dhs"),
 "net": ("Women who used the internet", "%", 1, "dhs"), "tfr": ("Births per woman, survey", "", 0, "dhs"),
 "pop": ("Population", "", 0, "wd"), "hdi": ("Human development index", "", 1, "wd"),
}
DHS = {"litf": "ED_LITR_W_LIT", "power": "HC_ELEC_H_ELC", "stunt": "CN_NUTS_C_HA2", "u5": "CM_ECMR_C_U5M", "vax": "CH_VACC_C_BAS", "water": "WS_SRCE_P_IMP", "net": "CO_INUS_W_U12", "tfr": "FE_FRTR_W_TFR"}

def get(name, url, data=None, head={}):
    f = RAW / name
    if not f.exists():
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **head}), timeout=600) as r, open(f, "wb") as h:
                    while b := r.read(1 << 20): h.write(b)
                break
            except Exception as e:
                f.unlink(missing_ok=True)
                if i == 2: raise
                time.sleep(20)
    return f
def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower()); s = "".join(c for c in s if not unicodedata.combining(c)).replace("ı", "i").replace("ł", "l").replace("ø", "o").replace("đ", "d").replace("&", "and")
    s = re.sub(r"\(.*?\)", " ", s); s = re.sub(r"\b(state|province|provincia|region|prefecture|governorate|county|department|departamento|district|oblast|republic|krai|of|the|de|del|la|do|da|el|al|city|federal|autonomous|territory|municipality|metropolitan|wilayat|special|administrative|governorat|muhafazat|ken|fu|to)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)
def q(v): return None if v is None else float(f"{v:.4g}")

# ---- the regions on the map ----
units = [(f["properties"], shape(f["geometry"]).buffer(0)) for f in json.loads((HERE / "collector/shapes/states.json").read_text())["features"]]
listed = json.loads((HERE / "collector/shapes/states-list.json").read_text())
ne = json.loads(get("ne1.json", "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson").read_text())["features"]
shapes = [shape(f["geometry"]).buffer(0) for f in ne]; where = STRtree(shapes); info = []
for p, g in units:
    c = g.representative_point(); n = next((k for k in where.query(c) if shapes[k].contains(c)), None); n = where.nearest(c) if n is None else n
    info.append(ne[n]["properties"])
names = collections.defaultdict(dict)  # country -> normalised name -> unit number
for i, ((p, _), x) in enumerate(zip(units, info)):
    for n in [p["name"], x.get("name"), x.get("name_en"), x.get("gn_name"), x.get("woe_name"), *(x.get("name_alt") or "").split("|")]:
        if norm(n): names[p["country"]].setdefault(norm(n), i)
print(len(units), "map regions,", sum(1 for x in info if x), "with codes", flush=True)

data = collections.defaultdict(lambda: collections.defaultdict(dict))  # unit -> measure -> {year: value}
part = {}                                                              # (unit, measure) -> the larger region the figure is for

# ---- OECD ----
W = csv.DictReader(open(get("iso3.csv", "https://raw.githubusercontent.com/lukes/ISO-3166-Countries-with-Regional-Codes/master/all/all.csv"), encoding="utf-8"))
iso3 = {r["alpha-3"]: r["alpha-2"] for r in W}
FLOW = {"GDP": "ECO", "RATES": "LAB", "LIFE_EXP": "DEMO", "DENSITY": "DEMO", "SAFETY": "SOC", "ATTAIN": "EDU", "CARE": "HEALTH", "FERTILITY": "DEMO", "INC": "ECO"}
def pick(f, r):
    m, u = r["MEASURE"], r["UNIT_MEASURE"]; g = r.get
    if f == "GDP": return "gdp" if m == "GDP" and u == "USD_PPP_PS" and r["PRICES"] == "V" else None
    if f == "RATES": return "jobless" if m == "UNE_RATE" and g("SEX") == "_T" and g("AGE") == "Y15T64" else None
    if f == "LIFE_EXP": return "life" if g("SEX") == "_T" else None
    if f == "DENSITY": return "density" if u == "PS_KM2" else None
    if f == "ATTAIN": return "degree" if g("EDUCATION_LEV") == "ISCED11_5T8" and g("SEX") == "_T" and g("AGE") == "Y25T64" and g("Statistical operation") != "Standard error" else None
    if f == "CARE": return {"DOC": "doctors", "HB": "beds"}.get(m) if u == "10P3HB" else None
    if f == "FERTILITY": return "births" if m == "FERT_RATIO" and u == "BR_L_W" else None
    if f == "INC": return "income" if m == "B6N" and u == "USD_PPP_PS" and r["PRICES"] == "V" else None
    if f == "SAFETY": return {"HOMIC": "homicide", "MORT_ICDV_CRUDE_RATIO": "roads", "VEH_THEFT": "cartheft"}.get(m) if u == "CS_10P5PS" else {"BB_ACC": "broadband", "VOTERS_RATE": "vote", "VEH_STOCK_TOTAL": "cars" if u == "10P3HB" else None, "ROOMS": "rooms"}.get(m)
oecd = collections.defaultdict(lambda: collections.defaultdict(dict)); label = {}; land = {}
for f, d in FLOW.items():
    p = get(f"R_DF_{f}.csv", f"https://sdmx.oecd.org/public/rest/data/OECD.CFE.EDS,DSD_REG_{d}@DF_{f},/all?startPeriod=2005&dimensionAtObservation=AllDimensions&format=csvfilewithlabels")
    with open(p, encoding="utf-8-sig") as h:
        for r in csv.DictReader(h):
            if r["TERRITORIAL_LEVEL"] not in ("TL2", "TL3") or not r["OBS_VALUE"]: continue
            k = pick(f, r)
            if not k: continue
            a = r["REF_AREA"]; oecd[a][k][int(r["TIME_PERIOD"][:4])] = float(r["OBS_VALUE"]); label[a] = r["Reference area"]; land[a] = iso3.get(r["COUNTRY"], "")
    print("oecd", f, len(oecd), flush=True)
nuts = {}
for v in ("2024", "2021"):
    for l in (1, 2, 3):
        for f in json.loads(get(f"nuts{v}_{l}.json", f"https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_10M_{v}_4326_LEVL_{l}.geojson").read_text())["features"]:
            c = f["properties"]["NUTS_ID"]
            if c in oecd and c not in nuts: nuts[c] = shape(f["geometry"]).buffer(0)
codes = list(nuts); tree = STRtree([nuts[c] for c in codes]); hit = 0
for i, (p, g) in enumerate(units):
    best = []
    for j in tree.query(g):
        c = codes[j]; o = g.intersection(nuts[c]).area
        if o > .5 * g.area or o > .5 * nuts[c].area: best.append((o / (g.area + nuts[c].area - o), o / g.area, c))
    if best:
        iou, cov, c = max(best); chain = [c] if iou > .55 else []
        for _, co, d in sorted(((len(d), co, d) for _, co, d in best), reverse=True):
            if co > .8 and d not in chain and (not chain or len(d) < len(chain[0])): chain.append(d)
        if chain:
            if iou <= .55: chain = [None] + chain
            for n, d in enumerate(chain):
                if d is None: continue
                for k, v in oecd[d].items():
                    if k not in data[i]:
                        data[i][k] = v
                        if n: part[i, k] = label[d]
            hit += 1
byiso = collections.defaultdict(set)
for (p, _), x in zip(units, info):
    if x.get("iso_a2"): byiso[x["iso_a2"]].add(p["country"])
miss = collections.Counter()
for a in sorted(oecd, key=lambda a: len(a)):
    if a in nuts: continue
    for c in byiso.get(land[a], ()):
        i = names[c].get(norm(label[a]))
        if i is None: miss[c] += 1; continue
        hit += 1
        for k, v in oecd[a].items(): data[i][k].update(v) if k in data[i] and (i, k) not in part else data[i].__setitem__(k, v)
print("oecd matched", hit, "not matched by name:", miss.most_common(12), flush=True)

# ---- DHS surveys ----
alias = {"Congo": "Republic of the Congo", "Congo Democratic Republic": "Democratic Republic of the Congo", "Cote d'Ivoire": "Ivory Coast", "Kyrgyz Republic": "Kyrgyzstan", "Lao People's Democratic Republic": "Laos", "Timor-Leste": "East Timor", "Tanzania": "Tanzania", "Gambia": "The Gambia"}
got = tot = 0
for k, code in DHS.items():
    page, rows = 1, []
    while True:
        j = json.loads(get(f"dhs_{k}_{page}.json", f"https://api.dhsprogram.com/rest/dhs/data?indicatorIds={code}&breakdown=subnational&perpage=5000&page={page}&f=json").read_text()); rows += j["Data"]
        if page >= j["TotalPages"]: break
        page += 1
    for r in rows:
        if not r["IsPreferred"] or r["CharacteristicCategory"] != "Region": continue
        c = alias.get(r["CountryName"], r["CountryName"]); tot += 1; l = r["CharacteristicLabel"].strip(". ")
        for n in {l, *re.split(r"\s*[/,]\s*", l)}:
            i = names.get(c, {}).get(norm(n))
            if i is not None: data[i][k][int(r["SurveyYear"])] = r["Value"]; got += 1
print("dhs", got, "of", tot, flush=True)

# ---- Wikidata ----
SP = "SELECT ?iso ?pop ?area ?hdi (YEAR(?pt) AS ?py) WHERE { ?x wdt:P300 ?iso . OPTIONAL{?x p:P1082 ?ps. ?ps a wikibase:BestRank; ps:P1082 ?pop. OPTIONAL{?ps pq:P585 ?pt}} OPTIONAL{?x wdt:P2046 ?area} OPTIONAL{?x wdt:P1081 ?hdi} }"
wd = {}
for r in csv.DictReader(open(get("wd2.csv", "https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": SP}).encode(), {"Accept": "text/csv"}), encoding="utf-8")):
    y = int(r["py"] or 0); o = wd.get(r["iso"])
    if r["pop"] and (not o or y > o[1]): wd[r["iso"]] = (float(r["pop"]), y, float(r["hdi"]) if r["hdi"] else (o[2] if o else None))
from pyproj import Geod
geo = Geod(ellps="WGS84")
for i, ((p, g), x) in enumerate(zip(units, info)):
    w = wd.get(x.get("iso_3166_2"))
    if not w or not w[0]: continue
    y = w[1] or 2020; data[i]["pop"] = {y: w[0]}
    if w[2]: data[i]["hdi"] = {y: w[2]}
    if "density" not in data[i]:
        a = abs(geo.geometry_area_perimeter(g)[0]) / 1e6
        if a > 1: data[i]["density"] = {y: w[0] / a}

# ---- out ----
by = collections.defaultdict(dict); pool = collections.defaultdict(dict)  # many map regions share one source region, so each series is kept once
for i, m in data.items():
    p = units[i][0]
    for k, v in m.items():
        ys = sorted(v); y0 = ys[0]; e = [y0, [q(v.get(y)) for y in range(y0, ys[-1] + 1)]] if len(ys) > 1 and k not in DHS else [None, [[y, q(v[y])] for y in ys]]
        P = pool[p["country"]]; n = P.setdefault(json.dumps(e, separators=(",", ":")), len(P))
        by[p["country"]].setdefault(p["name"], {})[k] = [n, part[i, k]] if (i, k) in part else n
slug = lambda s: re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", s.lower()))
def dump(f, o): (OUT / f).write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
for c, r in by.items(): dump(f"r/{slug(c)}.json", {"p": [json.loads(e) for e in pool[c]], "r": r})
at = {(l[0], l[2]): n for n, l in enumerate(listed)}; snap = {}
for k in M:
    v = [None] * len(listed); yr = []
    for i, m in data.items():
        if k in m and (n := at.get((units[i][0]["name"], units[i][0]["country"]))) is not None: y = max(m[k]); v[n] = q(m[k][y]); yr.append(y)
    if yr: snap[k] = {"n": M[k][0], "u": M[k][1], "d": M[k][2], "s": M[k][3], "y": [min(yr), max(yr)], "v": v}
dump("regions.json", {"made": time.strftime("%Y-%m-%d"), "countries": {c: len(r) for c, r in by.items()}, "m": snap})
print({k: sum(x is not None for x in s["v"]) for k, s in snap.items()}); print(len(by), "countries,", sum(len(r) for r in by.values()), "regions")
