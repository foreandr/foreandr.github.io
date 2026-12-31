"""Fresh figures for every country, for Sentience. World Bank figures run a year or two behind; these are monthly and quarterly.
FRED (Federal Reserve Bank of St. Louis) needs no key for its CSV files. IMF gives monthly inflation for about 190 countries
and its own yearly estimates for nearly all of them. fred_series.json lists the FRED series that are still being updated.
Run: python collector/countries.py OUT WORLD      WORLD is a copy of the world-data branch.

OUT/index.json   what each series is, and the order of World Bank codes in the files below
OUT/w/F.x.bin    one table per series, yearly averages by country, to colour the map and replay it
OUT/c/XX.bin     one country: its recent series, and [code, year, value, rank, of] for everything the World Bank has on it"""
import collections, concurrent.futures as cf, csv, io, json, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from pack import table, untable, squeeze
OUT, WORLD = Path(sys.argv[1]), Path(sys.argv[2]); (OUT / "w").mkdir(parents=True, exist_ok=True); (OUT / "c").mkdir(exist_ok=True); NOW = time.gmtime().tm_year
def get(url, **h):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 foreandr.github.io data build", **h}), timeout=180) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404) or i == 3: raise
        except Exception:
            if i == 3: raise
        time.sleep(5 * (i + 1))
# key: name on the page, unit, months between figures, where it is from. Order is the order on the page.
M = {"cpi": ("Inflation over a year", "%", 1, "imf"), "jobless": ("Unemployment", "%", 1, "fred"), "bond": ("Government 10-year borrowing rate", "%", 1, "fred"), "short": ("Three-month interest rate", "%", 1, "fred"),
     "exports": ("Goods exports, a month (US$)", "$", 1, "fred"), "imports": ("Goods imports, a month (US$)", "$", 1, "fred"), "shares": ("Share prices (2015 = 100)", "", 1, "fred"), "house": ("House prices after inflation (2010 = 100)", "", 3, "fred"),
     "credit": ("Household and business debt (% of GDP)", "%", 3, "fred"), "fx": ("One US dollar buys, in local money", "", 1, "fred"), "reer": ("Currency strength against trading partners (2020 = 100)", "", 1, "fred"), "reserves": ("Foreign reserves, without gold (US$)", "$", 1, "fred"), "wui": ("Uncertainty in economists' reports", "", 3, "fred"),
     "growth": ("Economic growth, IMF estimate (%)", "%", 12, "weo"), "work": ("Unemployment, IMF estimate (%)", "%", 12, "weo"), "debt": ("Government debt, IMF estimate (% of GDP)", "%", 12, "weo"), "budget": ("Government budget balance, IMF estimate (% of GDP)", "%", 12, "weo"), "current": ("Current account, IMF estimate (% of GDP)", "%", 12, "weo"), "pc": ("GDP per person, IMF estimate (US$)", "$", 12, "weo")}
WEO = {"growth": "NGDP_RPCH", "work": "LUR", "debt": "GGXWDG_NGDP", "budget": "GGXCNL_NGDP", "current": "BCA_NGDPD", "pc": "NGDPDPC"}
C = [c for c in json.loads(get("https://api.worldbank.org/v2/country?format=json&per_page=400"))[1] if c["region"]["value"] != "Aggregates"]; two = {c["id"]: c["iso2Code"] for c in C}
two.update({"KOS": "XK", "WBG": "PS", "UVK": "XK"}); S = collections.defaultdict(dict)                 # S[key][country] = {(year, month): value}

def fred():
    F = json.loads((Path(__file__).parent / "fred_series.json").read_text()); jobs = [(k, c, s) for k in F for c, s in F[k].items()]
    def one(j):
        try: t = get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + j[2]).decode()
        except Exception as e: return j, None
        o = {}
        for r in list(csv.reader(io.StringIO(t)))[1:]:
            if len(r) == 2 and r[1] not in ("", "."): o[int(r[0][:4]), int(r[0][5:7])] = float(r[1])
        return j, o
    lost = 0
    with cf.ThreadPoolExecutor(8) as x:
        for (k, c, s), o in x.map(one, jobs):
            if o:
                m = 1e6 if k == "reserves" and max(o.values()) < 1e8 else 1; S[k][c] = {t: v * m for t, v in o.items()}
            else: lost += 1
    print("FRED", len(jobs) - lost, "series,", lost, "did not answer", flush=True); assert lost < len(jobs) * .2
def cpi():
    t = get("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/CPI/+/*.CPI._T.YOY_PCH_PA_PT.M?lastNObservations=240", Accept="application/vnd.sdmx.data+csv").decode("utf-8-sig")
    for r in csv.DictReader(io.StringIO(t)):
        c = two.get(r["COUNTRY"])
        if c and r["OBS_VALUE"] not in ("", "NaN"): y, m = r["TIME_PERIOD"].split("-M"); S["cpi"].setdefault(c, {})[int(y), int(m)] = float(r["OBS_VALUE"])
    print("IMF inflation", len(S["cpi"]), "countries", flush=True)
def weo():
    for k, code in WEO.items():
        for c, o in json.loads(get("https://www.imf.org/external/datamapper/api/v1/" + code))["values"][code].items():
            if c in two: S[k][two[c]] = {(int(y), 1): v for y, v in o.items() if v is not None and int(y) <= NOW}      # what has happened, not what is forecast
        print("IMF", k, len(S[k]), flush=True)
for f in (fred, cpi, weo):
    try: f()
    except Exception as e: print("::warning::", f.__name__, "failed:", repr(e)[:200], flush=True)
# Slips at the source: a level that falls or leaps by three quarters in one step, or prices falling by a third in a year
bad = []
for k, v in S.items():
    for c, o in v.items():
        last = None
        for t in sorted(o):
            q = o[t]
            if k == "cpi" and q < -30 or M[k][2] < 12 and k not in ("cpi", "jobless", "bond", "short", "wui") and last and t[0] >= NOW - 15 and not .25 < q / last < 4: bad.append(f"{k} {c} {t[0]}-{t[1]:02d}: {q:.4g} after {last or 0:.4g}"); del o[t]
            else: last = q
print(len(bad), "slips left out:", "; ".join(bad[:12]), flush=True)
assert sum(len(v) for v in S.values()) > 1200, "too little came back to publish"

# ---- one table per series, yearly averages
cat = []; mets = {}
for k, (name, u, step, src) in M.items():
    rows = {}
    for c, o in S[k].items():
        y = collections.defaultdict(list)
        for (a, _), v in o.items():
            if a >= 1960: y[a].append(v)
        rows[c] = {a: sum(v) / len(v) for a, v in y.items()}
    rows = {c: v for c, v in rows.items() if v}
    if len(rows) < 15: continue
    y0 = min(min(v) for v in rows.values()); y1 = max(max(v) for v in rows.values()); b = table(y0, y1 - y0 + 1, {c: [v.get(y) for y in range(y0, y1 + 1)] for c, v in rows.items()}); (OUT / "w" / f"F.{k}.bin").write_bytes(b)
    label = name + (" (%)" if u == "%" and "%" not in name else ""); cat.append([f"F.{k}", label, "Newest figures", y0, y1, len(rows), "imf" if src != "fred" else "fred"]); mets[k] = {"n": name.split(" (US$)")[0], "u": u, "m": step, "s": src}

# ---- everything the World Bank has on each country, with where it ranks that year
world = json.loads((WORLD / "catalogue.json").read_text()); codes = [x[0] for x in world["list"]]; every = collections.defaultdict(list)
for i, code in enumerate(codes):
    y0, n, r = untable((WORLD / "w" / f"{code}.bin").read_bytes()); by = {}
    for c, v in r.items():
        t = next((t for t in range(n - 1, -1, -1) if v[t] is not None), None)
        if t is None or y0 + t < NOW - 14: continue
        if t not in by: by[t] = [q[t] for q in r.values() if q[t] is not None]
        every[c].append([i, y0 + t, float(f"{v[t]:.4g}"), 1 + sum(q > v[t] for q in by[t]), len(by[t])])
places = 0
for c in sorted({*every, *(c for v in S.values() for c in v)}):
    s = {}
    for k in mets:
        o = S[k].get(c); step = M[k][2]
        if not o: continue
        a, z = min(o), max(o); n = (z[0] - a[0]) * 12 + z[1] - a[1]; seq = [o.get(((a[0] * 12 + a[1] - 1 + i) // 12, (a[0] * 12 + a[1] - 1 + i) % 12 + 1)) for i in range(0, n + 1, step)]; keep = 45 if step == 12 else 80 if step == 3 else 180
        cut = max(0, len(seq) - keep); t = a[0] * 12 + a[1] - 1 + cut * step; s[k] = [t // 12, t % 12 + 1, [None if v is None else float(f"{v:.4g}") for v in seq[cut:]]]
    (OUT / "c" / f"{c}.bin").write_bytes(squeeze(json.dumps({"s": s, "w": every.get(c, [])}, separators=(",", ":")).encode())); places += 1
figures = sum(len(o) for v in S.values() for o in v.values())
(OUT / "index.json").write_text(json.dumps({"made": time.strftime("%Y-%m-%d"), "m": mets, "codes": codes, "list": cat, "series": sum(len(v) for v in S.values()), "figures": figures}, ensure_ascii=False, separators=(",", ":")))
print(places, "countries,", sum(len(v) for v in S.values()), "fresh series,", figures, "figures,", sum(map(len, every.values())), "World Bank rows,", sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()), "bytes")
