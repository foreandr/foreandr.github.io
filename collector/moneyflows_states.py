"""Every US state's own books: where its money comes from and what it is spent on, plus who sits in its legislature and who gets federal money there.

python moneyflows_states.py RAW OUT
  Census Bureau, state and local government finances   2017 to the newest year, state governments only
  Open States                                         sitting state legislators
  USAspending                                         biggest receivers of federal money in each state this fiscal year
Pension and unemployment funds, power companies and liquor shops are left out, the way the Census defines general revenue and spending."""
import collections, csv, datetime, io, json, os, re, sys, time, urllib.request, zipfile

FIPS = "AL01 AK02 AZ04 AR05 CA06 CO08 CT09 DE10 DC11 FL12 GA13 HI15 ID16 IL17 IN18 IA19 KS20 KY21 LA22 ME23 MD24 MA25 MI26 MN27 MS28 MO29 MT30 NE31 NV32 NH33 NJ34 NM35 NY36 NC37 ND38 OH39 OK40 OR41 PA42 RI44 SC45 SD46 TN47 TX48 UT49 VT50 VA51 WA53 WV54 WI55 WY56".split()
IN = ["Federal government", "Personal income tax", "Sales tax", "Fuel, drink and other taxes", "Company income tax", "Property tax", "Licences and the rest", "Tuition, tolls and fees", "Everything else it earns", "Local governments"]
OUT = ["Medicaid and welfare", "Schools", "Universities", "Hospitals and public health", "Roads and transport", "Prisons", "Police and courts", "Running the government", "Nature, parks and housing", "Interest on debt", "Everything else"]


def money_in(c):
    k, n = c[0], c[1:]
    if k == "B": return 0
    if k == "D": return 9
    if k == "T": return {"40": 1, "09": 2, "41": 4, "01": 5}.get(n, 3 if n in ("10", "11", "12", "13", "14", "15", "16", "19") else 6)
    if k == "A" and n not in ("90", "91", "92", "93", "94"): return 7
    if k == "U": return 8


def money_out(c):
    k, n = c[0], c[1:]
    if k == "I": return 9 if n == "89" else None
    if k not in "EFGJKLMNQRS" or n in ("90", "91", "92", "93", "94") : return None
    if n in ("67", "68", "73", "74", "75", "77", "78", "79"): return 0
    if n in ("12",): return 1
    if n in ("16", "18"): return 2
    if n in ("19", "20", "21"): return 1 if k in "MQ" else 2 if n == "19" else 1
    if n in ("32", "36", "37", "38", "39"): return 3
    if n in ("44", "45", "01", "60", "87"): return 4
    if n in ("04", "05"): return 5
    if n in ("62", "24", "25", "66"): return 6
    if n in ("23", "29", "31", "26"): return 7
    if n in ("54", "55", "56", "59", "61", "50", "51", "52", "53", "80", "81"): return 8
    return 10


def get(url, path=None, data=None):
    if path and os.path.exists(path) and os.path.getsize(path) > 500: return open(path, "rb").read()
    for k in range(4):
        try: d = urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}), timeout=120).read(); break
        except Exception as e:
            if k == 3: raise
            time.sleep(4 * (k + 1))
    if path: open(path, "wb").write(d)
    return d


def books(raw):
    NAME = {q["fips"]: q["name"] for q in json.loads(get("https://api.usaspending.gov/api/v2/recipient/state/"))}
    base = "https://www2.census.gov/programs-surveys/gov-finances/tables/"; years = [int(y) for y in re.findall(r'href="(20\d\d)/"', get(base).decode("latin1")) if int(y) >= 2017]; B = {}; pop = {}
    for y in years:
        m = re.findall(r'href="([^"]*Individual_Unit_Files?\.zip)"', get(f"{base}{y}/").decode("latin1"))
        if not m: continue
        z = zipfile.ZipFile(io.BytesIO(get(f"{base}{y}/{m[0]}", f"{raw}/units{y}.zip"))); f = [n for n in z.namelist() if n.endswith("statetypepu.txt")][0]; odd = collections.Counter()
        for l in z.read(f).decode("latin1").splitlines():
            st, typ, c, v = l[:2], l[2], l[4:7], int(l[7:20])
            if typ != "2": continue
            a, b = money_in(c), money_out(c); d = B.setdefault(st, {}).setdefault(y, [[0] * len(IN), [0] * len(OUT), 0])
            if a is not None: d[0][a] += v * 1000
            if b is not None: d[1][b] += v * 1000
            if c in ("49U", "64V"): d[2] += v * 1000
            if b == 10: odd[c] += v
        pid = [n for n in z.namelist() if "Fin_PID" in n][0]
        for l in z.read(pid).decode("latin1").splitlines():
            if l[2] == "0":
                assert re.sub(" ", "", l[12:40]).startswith(NAME[l[:2]].upper().replace(" ", "")[:8]), (y, l[:40])      # the state numbers mean what we think
                q = re.search(r"(\d{6,8})(\d\d)\s", l[64:]); pop.setdefault(l[:2], {})[y] = int(q[1]) if q else 0
        print(y, len(B), "states", [(c, round(v / 1e6, 1)) for c, v in odd.most_common(7)], file=sys.stderr)
    return B, pop


def main(raw, dst):
    os.makedirs(raw, exist_ok=True); os.makedirs(dst + "/s", exist_ok=True); B, pop = books(raw); S = []; code = sorted(B)
    now = datetime.date.today(); fy = now.year + (now.month >= 10) - 1; week = now.strftime("%G%V")
    names = {q["fips"]: q["name"] for q in json.loads(get("https://api.usaspending.gov/api/v2/recipient/state/"))}
    alpha = {f[2:]: f[:2] for f in FIPS}
    for f in (f[2:] for f in FIPS):
        c = f
        if c not in B or f == "11": continue
        ab, y = alpha[f], sorted(B[c]); L = []
        try: L = [[r["name"], r["current_party"].split("/")[0], r["current_district"], {"upper": 1, "lower": 0, "legislature": 1}.get(r["current_chamber"], 0)] for r in csv.DictReader(io.StringIO(get(f"https://data.openstates.org/people/current/{ab.lower()}.csv", f"{raw}/{ab}-{week}.csv").decode("utf8")))]
        except Exception as e: print("::warning::no legislators for", ab, repr(e)[:80])
        G = []
        try:
            j = json.loads(get("https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/", f"{raw}/{ab}-top-{week}.json", json.dumps({"filters": {"time_period": [{"start_date": f"{fy - 1}-10-01", "end_date": f"{fy}-09-30"}], "recipient_locations": [{"country": "USA", "state": ab}]}, "limit": 40, "page": 1}).encode())); time.sleep(.3)
            G = [[r["name"], round(r["amount"]), r.get("recipient_id") or ""] for r in j["results"] if not re.search("MULTIPLE RECIPIENTS|REDACTED|PRIVATE INDIV", r["name"])][:25]
        except Exception as e: print("::warning::no receivers for", ab, repr(e)[:80])
        T = collections.Counter((q[3], "D" if q[1].startswith("Democrat") else "R" if q[1].startswith("Republican") else "O") for q in L)
        S.append([ab, names[f], pop[c].get(y[-1]) or max(pop[c].values()), [[q, *B[c][q]] for q in y], [[T[k, p] for p in "DRO"] for k in (1, 0)]])
        json.dump({"law": L, "top": G}, open(f"{dst}/s/{ab}.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"in": IN, "out": OUT, "fy": fy, "states": S}, open(dst + "/states.json", "w"), ensure_ascii=False, separators=(",", ":")); return S


if __name__ == "__main__":
    S = main(*sys.argv[1:3]); assert len(S) == 50; print(len(S), "states,", sum(sum(map(sum, s[4])) for s in S), "legislators,", os.path.getsize(sys.argv[2] + "/states.json"))
