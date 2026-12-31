"""Sentience's news desk: hunts Toronto, Canada's cities, big cities abroad, every country and its regions.
Usage: python collector/desk_sentience.py OUT_FOLDER WORLD_FOLDER [DOWNLOAD_FOLDER]"""
import collections, csv, io, json, math, re, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); csv.field_size_limit(10**9)
from desk import *; from pack import untable
OUT, WORLD = Path(sys.argv[1]), Path(sys.argv[2]); RAW = Path(sys.argv[3] if len(sys.argv) > 3 else tempfile.mkdtemp()); RAW.mkdir(exist_ok=True); HERE = Path(__file__).resolve().parent.parent
D = Desk("sentience"); rng = np.random.default_rng(7)
FRESH = {"atlas.json", "dash.csv"}  # everything else changes monthly at most, so a kept copy will do
def get(name, url):
    f = RAW / name
    if name in FRESH and "--fresh" in sys.argv: f.unlink(missing_ok=True); FRESH.discard(name)
    if not f.exists(): f.write_bytes(fetch(url, 600))
    return f
def attempt(f):
    n = len(D.all)
    try: f(); print(f.__name__, len(D.all) - n, "findings", flush=True)
    except Exception as e: print("FAILED", f.__name__, repr(e)[:300], flush=True); (__import__("traceback").print_exc() if "-v" in sys.argv else None)
CITYDATA = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/city-data/"
M = "January February March April May June July August September October November December".split()

# ============ Toronto by neighbourhood ============
hoods = [f["properties"] for f in json.loads((HERE / "sentience/data/toronto.json").read_text())["features"]]; H = [h["AREA_NAME"] for h in hoods]; HID = [h["HOOD_ID"] for h in hoods]; POP = np.array([h["POPULATION_2025"] for h in hoods], float)
CR = {"AUTOTHEFT": "Auto theft", "BREAKENTER": "Break and enter", "THEFTFROMMV": "Theft from vehicles", "BIKETHEFT": "Bike theft", "ROBBERY": "Robbery", "ASSAULT": "Assault", "SHOOTING": "Shootings", "HOMICIDE": "Homicide"}
YS = list(range(2014, 2026)); CNT = {k: np.array([[h.get(f"{k}_{y}") or 0 for y in YS] for h in hoods], float) for k in CR}
TPS = "Toronto Police, neighbourhood crime rates"
def crime():
    for k, name in CR.items():
        c = CNT[k]; city = c.sum(0); last, base = c[:, -1], c[:, -4:-1].mean(1); trend = city[-1] / city[-4:-1].mean(); exp = np.maximum(base * trend, .5)
        phi = max(1, float(np.median((last - exp) ** 2 / exp)) / .455); z = (last - exp) / np.sqrt(phi * exp * (1 + trend / 3)); D.tested("neighbourhood changes", len(z)); ct = (trend - 1) * 100
        for i in np.argsort(-np.abs(z))[:14]:
            if abs(z[i]) < 3 or max(last[i], base[i]) < 12: continue
            up = last[i] > base[i]; ch = (last[i] / base[i] - 1) * 100
            if up != (z[i] > 0) or abs(ch) < 15: continue
            D.add(f"hood:{k}:{HID[i]}", "worse" if up else "better", H[i], f"{name} in {H[i]} {'jumped' if up else 'fell'} {abs(ch):.0f}% while the city {'rose' if ct > 0 else 'fell'} {abs(ct):.0f}%" if (ct > 0) != up or abs(ct) < 1 else f"{name} in {H[i]} {'rose' if up else 'fell'} {abs(ch):.0f}%, against {abs(ct):.0f}% citywide",
                f"{last[i]:.0f} reports in 2025. It averaged {base[i]:.0f} a year from 2022 to 2024.", {"k": "line", "x0": 2014, "u": "per 100,000", "s": [{"n": H[i], "v": [sig(v / POP[i] * 1e5, 3) for v in c[i]], "hi": 1}, {"n": "Toronto", "v": [sig(v / POP.sum() * 1e5, 3) for v in city]}]}, smooth(abs(z[i]), 4) * (1 if max(last[i], base[i]) >= 40 else .75),
                "Compared with what this neighbourhood would see if it had simply followed the city.", "Reported crime only. Rates use today's population for every year." + (" Small numbers swing a lot." if max(last[i], base[i]) < 40 else ""), TPS, "crime:" + k, scope="toronto", hood=HID[i], go={"crime": k})
        pk = int(np.argmax(city)); ch = (city[-1] / city[pk] - 1) * 100
        if pk < 11 and ch < -15: D.add(f"city:{k}", "better", "Toronto", f"{'Homicides are' if k == 'HOMICIDE' else name + (' are' if name.endswith('s') and k != 'THEFTFROMMV' else ' is')} down {abs(ch):.0f}% from the {YS[pk]} peak", f"{city[-1]:,.0f} reported in 2025, against {city[pk]:,.0f} in {YS[pk]}. Each small map is one year, darker means a higher rate.", {"k": "maps", "crime": k, "years": YS}, .62 + min(.3, abs(ch) / 200), "Total reports across all 158 neighbourhoods.", "Reported crime only.", TPS, "crime:" + k, scope="toronto", go={"crime": k})
        elif pk == 11: D.add(f"city:{k}", "worse", "Toronto", f"{name} hit its highest level in 12 years", f"{city[-1]:,.0f} reported in 2025. The figures start in 2014.", {"k": "maps", "crime": k, "years": YS}, .85, "Total reports across all 158 neighbourhoods.", "Reported crime only.", TPS, "crime:" + k, scope="toronto", go={"crime": k})
        o = np.argsort(-last); top = o[:16]; share, pop = last[top].sum() / last.sum() * 100, POP[top].sum() / POP.sum() * 100
        if share > 2.2 * pop and last.sum() > 150: D.add(f"share:{k}", "gap", "Toronto", f"{share:.0f}% of Toronto's {name.lower()} {'happen' if name.endswith('s') and k != 'THEFTFROMMV' else 'happens'} in 16 of its 158 neighbourhoods", f"Those 16 hold {pop:.0f}% of residents. The most reports came from {H[o[0]]}, {H[o[1]]} and {H[o[2]]}.", {"k": "pie", "rows": [["The 16 busiest", sig(share, 3), 1], ["The other 142", sig(100 - share, 3)]], "u": "%"}, .45 + min(.4, (share / pop - 2) / 6), "Neighbourhoods ranked by reports in 2025, top tenth taken.", "Downtown areas fill with visitors, so residents are not the only people there.", TPS, "crime:" + k, scope="toronto", go={"crime": k})
TPSQ = {"ASSAULT": "Assault", "AUTOTHEFT": "Auto_Theft", "BREAKENTER": "Break_and_Enter", "ROBBERY": "Robbery", "THEFTFROMMV": "Theft_From_Motor_Vehicle", "BIKETHEFT": "Bicycle_Thefts", "SHOOTING": "Shooting_and_Firearm_Discharges"}
PLACE = {"Jails / Detention Centres": "jails and detention centres", "Other Commercial / Corporate Places (For Profit, Warehouse, Corp. Bldg": "businesses", "Apartment (Rooming House, Condo)": "apartment buildings", "Single Home, House (Attach Garage, Cottage, Mobile)": "houses", "Streets, Roads, Highways (Bicycle Path, Private Road)": "streets", "Parking Lots (Apt., Commercial Or Non-Commercial)": "parking lots", "Bar / Restaurant": "bars and restaurants", "Convenience Stores": "convenience stores"}
def why():
    """When a neighbourhood jumps, look at the single records behind it: is one kind of place, or one spot, doing it?"""
    import urllib.parse
    def ask(k, where, by):
        q = {"where": where, "groupByFieldsForStatistics": by, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}]), "f": "json", "resultRecordCount": 2000}
        r = json.loads(fetch(f"https://services.arcgis.com/S9th0jAJ7bqgIRjw/arcgis/rest/services/{TPSQ[k]}_Open_Data/FeatureServer/0/query?" + urllib.parse.urlencode(q), 60)); return sorted(((f["attributes"]["n"], f["attributes"].get(by)) for f in r["features"]), key=lambda x: -x[0])
    n = 0
    for f in [f for f in D.all.values() if f["id"].startswith("hood:") and f["k"] == "worse"]:
        k = f["go"]["crime"]; h = f"HOOD_158='{int(f['hood'])}'"
        try: a = ask(k, h + " AND OCC_YEAR='2025'", "LOCATION_TYPE"); tot = sum(x for x, _ in a)
        except Exception as e: print("why", k, repr(e)[:80]); continue
        if not a or not tot or a[0][0] < 10 or a[0][0] / tot < .3: continue
        what = a[0][1]; o = dict((y, x) for x, y in ask(k, h + " AND LOCATION_TYPE='" + what.replace("'", "''") + "'", "OCC_YEAR")); hist = [o.get(str(y), 0) for y in YS]; spot = ask(k, h + " AND OCC_YEAR='2025' AND LOCATION_TYPE='" + what.replace("'", "''") + "'", "LONG_WGS84"); one = spot[0][0] / a[0][0]; pl = PLACE.get(what, re.sub(r"\s*\(.*", "", what).lower()); n += 1
        f["why"] = f"{a[0][0]:,} of the {tot:,} reports were at {pl}" + (f", {'all' if one > .99 else f'{spot[0][0]:,}'} of them mapped to one spot" if one > .8 and a[0][0] > 20 else "") + f". The most in any year before 2023 was {max(hist[:-3]):,}."
        if a[0][0] / tot > .6 and one > .8: f["s"] = 1.0; f["h"] = f"{CR[k]} in {f['p']} {'rose' if 'rose' in f['h'] else 'jumped'}, and one place accounts for {a[0][0] / tot * 100:.0f}% of it"; f["c"] = {"k": "line", "x0": 2014, "u": "reports", "s": [{"n": cap(pl), "v": hist, "hi": 1}, {"n": "Everywhere else there", "v": [int(t) - q for t, q in zip(CNT[k][HID.index(f["hood"])], hist)]}]}
    print("explained", n)
def cap(s): return s[:1].upper() + s[1:]
def spots():
    """Single addresses that took off, from leads.py, including ones a neighbourhood total hides."""
    L = json.loads((OUT / "leads.json").read_text())
    for l in L["leads"]:
        if l["kind"] != "spot": continue
        m = re.search(r"\((\d+)\)", l["hood"]); h = int(m[1]) if m else None
        if h not in [int(x) for x in HID] or (f"hood:{l['crime']}:{h}" in D.all and D.all[f"hood:{l['crime']}:{h}"].get("s") == 1.0): continue
        nm, v, pl = re.sub(r"\s*\(\d+\)", "", l["hood"]), l["counts"], PLACE.get(l["what"], re.sub(r"\s*\(.*", "", l["what"]).lower())
        D.add(f"spot:{l['crime']}:{h}", "worse", nm, f"One spot in {nm} had {v[-1]:,} {CR[l['crime']].lower()} reports, up from {v[-2]:,}", f"All in {l['years'][-1]}, all mapped to the same point. Police file it under {pl}.", {"k": "line", "x0": l["years"][0], "u": "reports", "s": [{"n": "This spot", "v": v, "hi": 1}]}, .72 + min(.2, v[-1] / 1000), f"One of {L['tests']:,} checks. Chance of a jump this big: under 1 in 1,000 after counting them all.", "Police move each point to a nearby corner, so check the address. More reports can mean more reporting.", TPS, "crime:spot", scope="toronto", hood=h, go={"crime": l["crime"]})
attempt(crime); attempt(why); attempt(spots)

atlas = json.loads(get("atlas.json", CITYDATA + "atlas/index.json").read_text()); order = [atlas["hoods"].index(h) for h in HID]; KM2 = np.array([atlas["km2"][i] for i in order])
FAM = {"income": "money", "lowincome": "money", "rentpain": "money", "jobless": "money", "degree": "money", "homeprice": "money", "rent": "money", "crowded": "money", "age": "age", "kidshare": "age", "oldshare": "age", "alone": "age", "renters": "home", "condos": "home", "towers": "home", "houses": "home", "transit": "trip", "drive": "trip", "walk": "trip", "cycle": "trip", "trees": "tree", "treesize": "tree"}
MET = {}
NICE = {"transit": "Commuting by transit", "drive": "Commuting by car", "walk": "Walking to work", "cycle": "Biking to work", "jobless": "Unemployment in the 2021 census", "crashes": "Serious road collisions", "treesize": "Average street tree width", "degree": "People with a degree", "biketheft": "Bike thefts since 2024", "newhomes": "New homes planned", "repairs": "Property standards cases"}
for m in atlas["metrics"]:
    v = np.array([np.nan if m["v"][i] is None else m["v"][i] for i in order], float)
    if m.get("c"): v = v / POP * 1000 if m["per"] == "k" else v / KM2
    MET[m["k"]] = (NICE.get(m["k"], m["n"]), v, "$" if m["unit"] == "$" else "%" if m["unit"] == "%" else "" if m.get("c") or m["unit"] == "year" else m["unit"], FAM.get(m["k"], m["g"]), m["per"] if m.get("c") else "", m)
for k, n in CR.items():
    if k not in ("HOMICIDE", "SHOOTING"): MET["c" + k] = (n, CNT[k][:, -3:].sum(1) / POP * 1000 / 3, "", "safe", "k", {"n": n})
per = {"k": " per 1,000 residents", "km2": " per square km", "": ""}; CITY = "City of Toronto Open Data"
def fm(k, v): n, _, u, _, p, m = MET[k]; return (f"{v:.0f}" if m.get("unit") == "year" else num(v, u)) + per[p]
def low(s): return s if s[:3] in ("TTC", "No-") or s.startswith("Bachelor") else s[0].lower() + s[1:]
SKIPODD = {"thefts", "biketheft", "crashes", "hydrants", "rec", "cycle", "walk", "ttcdep", "rooming", "income", "homeprice", "speeding", "variance"}
def outliers():
    for k, (n, v, u, f, p, m) in MET.items():
        if k in SKIPODD or k[0] == "c" and k[1:] in CR: continue
        ok = np.isfinite(v); t = np.log(v + np.nanmedian(v) * .1 + 1e-9) if p else v; z = oddness(np.where(ok, t, np.nan)); D.tested("neighbourhoods checked for being out of line", int(ok.sum())); i = int(np.nanargmax(np.abs(z)))
        if abs(z[i]) < 3.2: continue
        md = float(np.nanmedian(v)); x = v[i] / md if md else 0
        D.add(f"odd:{k}:{HID[i]}", "odd", H[i], f"{H[i]} has {x:.0f} times the usual rate of {low(n)}" if p and x > 2 else f"{H[i]} has {'by far ' if abs(np.sort(z)[-1 if z[i] > 0 else 0] - np.sort(z)[-2 if z[i] > 0 else 1]) > .6 else ''}the {'highest' if z[i] > 0 else 'lowest'} {'rate of ' if p else 'share of ' if u == '%' else ''}{low(n)} in Toronto", f"{fm(k, v[i])}. The middle neighbourhood has {fm(k, md)}.", {"k": "strip", "v": [sig(x, 3) for x in v], "ids": "hoods", "hi": i, "u": u or per[p].strip()}, smooth(abs(z[i]), 5) * .6, "Every dot is one of the 158 neighbourhoods.", m.get("s", ""), CITY, "hood:" + k, scope="toronto", hood=HID[i], go={"metric": k})
attempt(outliers)
west = np.array([np.mean([p[0] for p in (f["geometry"]["coordinates"][0] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"][0][0])]) for f in json.loads((HERE / "sentience/data/toronto.json").read_text())["features"]]); third = np.digitize(west, np.quantile(west, [1 / 3, 2 / 3]))
def links():
    ks = [k for k in MET if k not in ("hydrants", "walk", "ttcdep", "rooming", "thefts")]; dens = POP / KM2; inc = MET["income"][1]; found = []; fake = tests = 0
    for a in range(len(ks)):
        for b in range(a + 1, len(ks)):
            A, B = MET[ks[a]], MET[ks[b]]
            if A[3] == B[3] or A[4] and A[4] == B[4]: continue
            ok = np.isfinite(A[1]) & np.isfinite(B[1]); x, y = A[1][ok], B[1][ok]; tests += 1; r = rho(x, y); y2 = rng.permutation(y); z = [inc[ok], dens[ok]]
            if "money" in (A[3], B[3]): z = [dens[ok]]
            if abs(rho(x, y2)) > .45 and abs(without(x, y2, *z)) > .35: fake += 1
            if abs(r) < .45: continue
            pr = without(x, y, *z); t3 = third[ok]; parts = [rho(x[t3 == t], y[t3 == t]) for t in range(3)]; same = all(q * r > 0 and abs(q) > .2 for q in parts)
            if abs(pr) > .35 and pr * r > 0: found.append((abs(pr) * (1 if same else .6), ks[a], ks[b], r, pr, same, parts))
    D.tested("pairs of neighbourhood figures", tests); D.counts["false alarms when the same figures were shuffled"] = D.counts.get("false alarms when the same figures were shuffled", 0) + fake
    used = collections.Counter()
    for s, a, b, r, pr, same, parts in sorted(found, reverse=True):
        if used[a] >= 3 or used[b] >= 3 or len(used) > 46: continue
        used[a] += 1; used[b] += 1
        A, B = MET[a], MET[b]; ok = np.isfinite(A[1]) & np.isfinite(B[1]); res = oddness(ranks(B[1][ok]) - ranks(A[1][ok]) * r); far = np.where(ok)[0][np.argsort(-np.abs(res))[:2]]
        D.add(f"pair:{a}:{b}", "link", "Toronto", f"Where {low(A[0])} {'is' if not A[0].endswith('s') else 'are'} high, {low(B[0])} {'is' if not B[0].endswith('s') else 'are'} usually {'high too' if r > 0 else 'low'}", f"Each dot is a neighbourhood. {H[far[0]]} and {H[far[1]]} break the pattern most.", {"k": "scatter", "x": A[0] + per[A[4]], "y": B[0] + per[B[4]], "xu": A[2], "yu": B[2], "log": [int(bool(A[4]) or A[2] == "$"), int(bool(B[4]) or B[2] == "$")], "ids": "hoods", "p": [[sig(x, 3), sig(y, 3)] for x, y in zip(np.nan_to_num(A[1], nan=-1), np.nan_to_num(B[1], nan=-1))], "hi": [int(i) for i in far]}, .35 + s * .6,
            checks=[["Shows up across the city", 1], ["Still there after allowing for " + ("how packed the area is" if "money" in (A[3], B[3]) else "income and how packed the area is"), 1], ["Holds in the west, middle and east separately", int(same)]], w="Moving together does not prove one causes the other. Both could follow something not measured here.", src=CITY + ", 2021 census", topic="pair:" + min(a, b), scope="toronto", go={"metric": a if a in {m["k"] for m in atlas["metrics"]} else b})
attempt(links)

# ============ Toronto's own monthly dashboard ============
DASH = {"Average Home Price (City of Toronto)": ("The average home price", "$"), "Number of Home Sales (City of Toronto)": ("Home sales*", ""), "Unemployment Rate (Toronto Residents)": ("Unemployment", "%"), "Number of Consumer Bankruptcies for the City of Toronto": ("Personal bankruptcies*", ""), "Number of Business Bankruptcies for the City of Toronto": ("Business bankruptcies*", ""), "Percentage of Vacant Office Space": ("Empty office space", "%"), "Percentage of Vacant Industrial Space": ("Empty industrial space", "%"), "Residential Mortgages in Arrears 90 days or More for the Toronto CMA (%)": ("Mortgages three months behind*", "%"), "Food Bank Usage": ("Food bank visits*", ""), "TTC Monthly Ridership": ("TTC rides*", ""), "Size of Waiting List for Social Housing (Total Number)": ("The waiting list for social housing", ""), "Number of Children on Wait list for a Child Care Fee Subsidy": ("The waiting list for child care subsidies", ""), "Number of Licensed Child Care Spaces (Centre Based)": ("Licensed child care spaces*", ""), "Revenue from Land Transfer Tax": ("Land transfer tax revenue", "$"), "Shelter & Overnight Services Use - Singles (Average Individuals Per Night)": ("Single people in shelters*", ""), "Shelter & Overnight Services Use - Families (Average Individuals Per Night)": ("Family members in shelters*", ""), "Number of New Business Licences Issued": ("New business licences*", ""), "Number of Employment Insurance (E.I.) Beneficiaries": ("People on employment insurance*", ""), "Libraries Number of Library Visits": ("Library visits*", ""), "Libraries Circulation of Materials": ("Library loans*", ""), "Percentage who are Self-Employed (Toronto Residents)": ("Self-employment", "%"), "Rent Bank Grants Issued": ("Rent bank grants*", ""), "Average Actual Hours at Main Job (worked in reference week)": ("Average hours at the main job*", "hours"), "Committee of Adjustment Number of Applications": ("Requests to bend building rules*", ""), "CPI - Consumer Price Index - Toronto (% Change)": ("Inflation in Toronto", "%")}
def dash():
    want = {re.sub(r"\s+", " ", k).strip(): v for k, v in DASH.items()}; h = collections.defaultdict(dict); way = {}; kind = {}
    pk = json.loads(fetch("https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show?id=toronto-s-dashboard-key-indicators"))["result"]["resources"]; u = next(r["url"] for r in pk if r["format"] == "CSV" and r["url"].endswith("torontos-dashboard-key-metrics.csv"))
    for r in csv.DictReader(open(get("dash.csv", u), encoding="utf-8-sig")):
        n = re.sub(r"\s+", " ", r["measure_name"]).strip()
        if n in want and r["measure_value"] and r["interval_type"] in "mq": h[n][(int(r["year"]), int(r["period_number_in_year"]))] = float(r["measure_value"]) * (100 if r["value_type"] == "p" else 1); way[n] = {"Up": 1, "Down": -1}.get(r["desired_direction"], 0); kind[n] = r["interval_type"]
    for n, s in h.items():
        name, unit = want[n]; many = name.endswith("*"); name = name.rstrip("*"); w = 12 if kind[n] == "m" else 4; ks = sorted(s); a, b = ks[0], ks[-1]; full = [s.get((y, p)) for y in range(a[0], b[0] + 1) for p in range(1, w + 1)]; full = full[a[1] - 1:len(full) - (w - b[1])]
        v = np.array([np.nan if x is None else x for x in full]); avg = np.array([np.nanmean(v[max(0, i - w + 1):i + 1]) if i >= w - 1 and np.isfinite(v[max(0, i - w + 1):i + 1]).sum() > w * .7 else np.nan for i in range(len(v))])
        if len(v) < w * 4 or not np.isfinite(avg[-1]) or not np.isfinite(avg[-1 - w]): continue
        D.tested("city figures against their own past", len(v)); cur, ago = avg[-1], avg[-1 - w]; ch = (cur / ago - 1) * 100; pts = unit == "%"; yoy = np.array([avg[i] / avg[i - w] - 1 for i in range(2 * w - 1, len(avg))]); z = (yoy[-1] - np.nanmedian(yoy)) / (np.nanstd(yoy) or 1); up = cur > ago; past = avg[:-1]
        hi = np.where(past >= cur)[0]; lo = np.where(past <= cur)[0]; yr = lambda i: a[0] + (a[1] - 1 + i) // w; now = f"{M[b[1] - 1]} {b[0]}" if w == 12 else f"the {['first', 'second', 'third', 'last'][b[1] - 1]} quarter of {b[0]}"; be = "are" if many else "is"; have = "have" if many else "has"
        since = (b[0] - yr(hi[-1])) if up and len(hi) else (b[0] - yr(lo[-1])) if not up and len(lo) else 99
        if since == 99: head = f"{name} {have} never been {'higher' if up else 'lower'}"; s0 = .8
        elif since >= 4: head = f"{name} {be} at {'their' if many else 'its'} {'highest' if up else 'lowest'} since {yr(hi[-1]) if up else yr(lo[-1])}"; s0 = .5 + min(.25, since / 50)
        elif abs(ch) >= 4 and (not pts or abs(cur - ago) >= .3): head = f"{name} {be} {'up' if up else 'down'} {abs(cur - ago):.1f} points in a year" if pts else f"{name} {be} {'up' if up else 'down'} {abs(ch):.0f}% in a year"; s0 = .3
        else: continue
        good = way[n] * (1 if up else -1) * (0 if "Home Price" in n or "Committee" in n or "Self-Employed" in n else 1); fmt = lambda x: num(x, unit)
        D.add(f"dash:{n[:40]}", "better" if good > 0 else "worse" if good < 0 else "trend", "Toronto", head, f"{'Averaged over the past year' if w == 12 else 'Averaged over four quarters'}: {fmt(cur)}, against {fmt(ago)} a year before. Newest figure: {fmt(v[-1])} in {now}." + (f" Records here start in {a[0]}." if since == 99 else ""), {"k": "line", "x0": a[0] + (a[1] - 1) / w, "step": 1 / w, "u": unit, "s": [{"n": "Past year's average", "v": [None if not math.isfinite(x) else sig(x) for x in avg], "hi": 1}, {"n": "Each month" if w == 12 else "Each quarter", "v": [None if not math.isfinite(x) else sig(x) for x in v], "faint": 1}]}, min(1, s0 + min(.2, abs(z) / 15)), f"The average of the past {w} {'months' if w == 12 else 'quarters'}, checked against every earlier one. Good or bad is the city's own label for this figure.", "Dollar figures are not adjusted for inflation." if unit == "$" else "", "City of Toronto, dashboard key indicators", "dash:" + name, scope="toronto")
attempt(dash)

# ============ Canada's cities ============
SC = "https://www150.statcan.gc.ca/n1/tbl/csv/{}-eng.zip"; city = lambda g: re.sub(r"\s*\[.*", "", re.sub(r"\s*-\s*", "-", re.sub(r"\s*\(CMA\)", "", g)).split(",")[0]).strip().replace("St.Cath", "St. Cath")
def rows(t):
    z = zipfile.ZipFile(get(t + ".zip", SC.format(t))); n = next(x for x in z.namelist() if "MetaData" not in x)
    for r in csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig")):
        if r["VALUE"] and "part" not in r["GEO"] and "excluding" not in r["GEO"]: yield r
CMA = {}
def cities():
    T = collections.defaultdict(lambda: collections.defaultdict(dict)); pop = collections.defaultdict(dict)
    for r in rows("17100148"):
        if "(CMA)" in r["GEO"] and r["Gender"].startswith("Total") and r["Age group"] == "All ages": pop[city(r["GEO"])][int(r["REF_DATE"])] = float(r["VALUE"])
    for r in rows("14100461"):
        if r["Gender"].startswith("Total") and r["Labour force characteristics"] == "Unemployment rate" and r["Age group"] in ("15 years and over", "15 to 24 years"): T["jobless" if r["Age group"][3:6] == "yea" else "youth"][city(r["GEO"])][int(r["REF_DATE"])] = float(r["VALUE"])
    for r in rows("34100127"): T["vacant"][city(r["GEO"])][int(r["REF_DATE"][:4])] = float(r["VALUE"])
    for r in rows("34100133"):
        if r["Type of structure"] == "Apartment structures of six units and over" and r["Type of unit"] == "Two bedroom units": T["rent"][city(r["GEO"])][int(r["REF_DATE"][:4])] = float(r["VALUE"])
    for r in rows("35100026"):
        k = {"Crime severity index": "csi", "Violent crime severity index": "vcsi"}.get(r["Statistics"])
        if k and "[" in r["GEO"] and re.search(r"\[\d{5}", r["GEO"]): T[k][city(r["GEO"])][int(r["REF_DATE"][:4])] = float(r["VALUE"])
    st = collections.defaultdict(collections.Counter); mo = collections.Counter()
    for r in rows("34100154"):
        if r["Housing estimates"] == "Housing starts" and r["Type of unit"] == "Total units": st[city(r["GEO"])][int(r["REF_DATE"][:4])] += float(r["VALUE"]); mo[(city(r["GEO"]), int(r["REF_DATE"][:4]))] += 1
    for c, p in pop.items():
        for y in p:
            if y - 1 in p: T["grow"][c][y] = (p[y] / p[y - 1] - 1) * 100
            if mo[(c, y)] == 12: T["starts"][c][y] = st[c][y] / p[y] * 1000
    N = {"jobless": ("unemployment", "%", -1, "Statistics Canada, table 14-10-0461"), "youth": ("youth unemployment", "%", -1, "Statistics Canada, table 14-10-0461"), "vacant": ("rental vacancy", "%", 1, "CMHC, Statistics Canada table 34-10-0127"), "rent": ("rent for a two-bedroom", "$", -1, "CMHC, Statistics Canada table 34-10-0133"), "csi": ("crime severity", "", -1, "Statistics Canada, table 35-10-0026"), "vcsi": ("violent crime severity", "", -1, "Statistics Canada, table 35-10-0026"), "grow": ("population growth", "%", 0, "Statistics Canada, table 17-10-0148"), "starts": ("new homes started per 1,000 people", "", 1, "CMHC, Statistics Canada table 34-10-0154")}
    for k, (n, u, way, src) in N.items():
        t = {c: v for c, v in T[k].items() if c in pop}; y1 = max(t["Toronto"]); t = {c: v for c, v in t.items() if y1 in v}; CMA[k] = (n, u, t); nm = sorted(t, key=lambda c: -t[c][y1]); y0 = max(min(t["Toronto"]), y1 - 30); D.tested("Canadian city figures", sum(len(v) for v in t.values()))
        if len(t) < 12: continue
        lines = lambda c: {"k": "line", "x0": y0, "u": u, "many": 1, "s": [{"n": c, "v": [sig(t[c].get(y), 3) for y in range(y0, y1 + 1)], "hi": 1}] + [{"n": o, "v": [sig(t[o].get(y), 3) for y in range(y0, y1 + 1)]} for o in nm if o != c]}
        r = nm.index("Toronto") + 1; same = [c for c in t if y1 - 10 in t[c]]; was = sorted(same, key=lambda c: -t[c][y1 - 10]).index("Toronto") + 1 if "Toronto" in same else r; v = t["Toronto"][y1]; m = med([x[y1] for x in t.values()])
        end = "highest" if r <= len(t) / 2 else "lowest"; pos = r if end == "highest" else len(t) - r + 1; bad = way * (1 if end == "lowest" else -1)
        D.add(f"cma:{k}:Toronto", "worse" if bad > 0 and pos < 12 else "better" if bad < 0 and pos < 12 else "trend", "Toronto", f"Toronto has the {'' if pos == 1 else ordinal(pos) + ' '}{end} {n} of Canada's {len(t)} biggest cities", f"{cap(num(v, u))} in {y1}. The middle city had {num(m, u)}." + (f" Ten years earlier Toronto was {ordinal(was if end == 'highest' else len(same) - was + 1)} {end}." if len(same) > 11 else ""), {"k": "bars", "u": u, "rows": [[c, sig(t[c][y1], 3), int(c == "Toronto")] for c in nm]}, .42 + (.3 if pos <= 3 else .15 if pos <= 8 else 0) + min(.15, abs(r - was) / 60), "Metro areas, not just the city proper.", "", src, "cma:" + k, scope="toronto")
        d = [(c, t[c][y1], t[c][y1 - 5]) for c in t if y1 - 5 in t[c] and t[c][y1 - 5]]; ch = np.array([(a / b - 1) * 100 if u != "%" else a - b for _, a, b in d]); z = oddness(ch)
        for i in sorted({int(np.argmax(z)), int(np.argmin(z))}):
            if abs(z[i]) < 2: continue
            c, a, b = d[i]; up = ch[i] > np.median(ch); real = "rose" if a > b else "fell"; good = way * (1 if a > b else -1); amount = f"{abs(ch[i]):.0f}%" if u != "%" else f"{abs(ch[i]):.1f} points"
            D.add(f"cma:{k}:{c}", "better" if good > 0 else "worse" if good < 0 else "odd", c, f"No big Canadian city saw {n} {'rise' if up else 'fall'} like {c}" if (a > b) == up else f"{c}'s {n} barely moved while other cities' {'rose' if np.median(ch) > 0 else 'fell'}", f"It {real} {amount} in five years, from {num(b, u)} to {num(a, u)}. The usual change was {'up' if np.median(ch) > 0 else 'down'} {abs(np.median(ch)):.1f}{'%' if u != '%' else ' points'}.", lines(c), smooth(abs(z[i]), 3) * .85, f"Five-year change, compared across {len(d)} metro areas.", "Smaller cities swing more.", src, "cma:" + k, scope="toronto" if c == "Toronto" else "canada")
attempt(cities)

# ============ Toronto against big cities abroad (OECD) ============
BIG = "CAN01F Toronto,CAN02F Montreal,CAN03F Vancouver,USA01F New York,USA03F Chicago,USA02F Los Angeles,USA11F Boston,USA08F Houston,USA09F Miami,USA05F San Francisco,USA14F Seattle,USA04F Washington,USA10F Atlanta,USA07F Dallas,USA06F Philadelphia,USA13F Detroit,UK001F London,UK008F Manchester,FR001F Paris,DE001F Berlin,DE002F Hamburg,DE005F Frankfurt,ES001F Madrid,ES002F Barcelona,IT001F Rome,IT002F Milan,NL001F Amsterdam,SE001F Stockholm,NO001F Oslo,FI001F Helsinki,HU001F Budapest,JPN01F Tokyo,JPN02F Osaka,KOR01F Seoul,KOR02F Busan,NZL01F Auckland,MEX01F Mexico City,MEX03F Monterrey,CL011F Santiago,COL01F Bogotá,JPN001F Tokyo,JPN002F Osaka,KOR001F Seoul,AUS002F Sydney,AUS001F Melbourne,USA001F New York,USA005F Chicago,USA002F Los Angeles,MEX001F Mexico City"
def abroad():
    B = dict(x.split(" ", 1) for x in BIG.split(",")); L = {}
    f = RAW / "cities-oecd.json"
    if not f.exists():
        want = {"DENSITY": ("TERR", lambda r: r["MEASURE"] == "POP_DEN"), "LABOUR": ("LAB", lambda r: r["MEASURE"] == "UNE_RATE" and r["AGE"] == "Y_GE15"), "ORIGIN": ("DEMO", lambda r: r["ORIGIN"] == "FB" and r["SEX"] == "_T" and r["UNIT_MEASURE"] == "PT_POP"), "GREEN_AREA": ("ENV", lambda r: r["UNIT_MEASURE"] == "M2_PS"), "DEPEND": ("DEMO", lambda r: r["AGE"] == "Y_GE65")}
        for k, (d, ok) in want.items():
            o = L.setdefault(k, {}); p = get(f"DF_{k}.csv", f"https://sdmx.oecd.org/public/rest/data/OECD.CFE.EDS,DSD_FUA_{d}@DF_{k},/all?startPeriod=2000&dimensionAtObservation=AllDimensions&format=csvfilewithlabels")
            for r in csv.DictReader(open(p, encoding="utf-8-sig")):
                if r["REF_AREA"] in B and r["TERRITORIAL_LEVEL"] == "FUA" and r["OBS_VALUE"] and int(r["TIME_PERIOD"]) <= 2026 and ok(r): o.setdefault(B[r["REF_AREA"]], {})[r["TIME_PERIOD"]] = float(r["OBS_VALUE"])
        f.write_text(json.dumps(L))
    L = json.loads(f.read_text()); T = {"DENSITY": ("People packed into each square km", "", "packed"), "LABOUR": ("Unemployment", "%", ""), "ORIGIN": ("Residents born in another country", "%", ""), "GREEN_AREA": ("Green space per person, in square metres", "", ""), "DEPEND": ("People over 65 for every 100 of working age", "", "")}
    for k, (n, u, _) in T.items():
        t0 = max(int(y) for y in L[k]["Toronto"]); r = []
        for c, v in L[k].items():
            ys = [int(y) for y in v if abs(int(y) - t0) <= 2]
            if ys: r.append((c, v[str(min(ys, key=lambda y: abs(y - t0)))]))
        r.sort(key=lambda x: -x[1]); p = [c for c, _ in r].index("Toronto") + 1; m = med([x for _, x in r]); v = dict(r)["Toronto"]; D.tested("big city comparisons", len(r)); end = "highest" if p <= len(r) / 2 else "lowest"; q = p if end == "highest" else len(r) - p + 1
        if len(r) < 10: continue
        h = {"ORIGIN": f"{'No' if p == 1 else 'Only ' + str(p - 1)} big city in this set of {len(r)} has a bigger immigrant share than Toronto" if p <= 3 else f"Toronto's immigrant share is {ordinal(p)} of {len(r)} big cities", "GREEN_AREA": f"Toronto has {v / m:.1f} times the green space of a typical big city" if v > m * 1.1 else (f"Toronto has about as much green space as a typical big city" if abs(v / m - 1) < .08 else "Toronto has less green space per person than most big cities"), "DENSITY": f"Toronto is less crowded than {p - 1} of {len(r)} big cities", "LABOUR": f"Toronto's unemployment was {ordinal(q)} {end} of {len(r)} big cities", "DEPEND": f"Toronto is {'younger' if v < m else 'older'} than most big cities"}[k]
        D.add(f"world:{k}", "trend", "Toronto", h, f"{n}: {num(v, u)}, against {num(m, u)} in the middle city. Figures from {t0}, or within two years of it.", {"k": "bars", "u": u, "rows": [[c, sig(x, 3), int(c == "Toronto")] for c, x in r]}, .5 + (.2 if q <= 3 else .05), "Whole metro areas, drawn the same way everywhere by the OECD.", "Cities without a figure are left out, not counted as zero.", "OECD, cities and functional urban areas", "world:" + k, scope="toronto")
attempt(abroad)

# ============ Countries ============
cat = json.loads((WORLD / "catalogue.json").read_text()); W = {}; NAME = {f["properties"]["iso"]: f["properties"]["name"].replace("People's Republic of ", "").replace("United States of America", "the United States") for f in json.loads((HERE / "collector/shapes/countries-far.json").read_text())["features"] if f["properties"].get("iso")}
for x in cat["list"]: W[x[0]] = (x, *untable((WORLD / "w" / f"{x[0]}.bin").read_bytes()))
def split(t):
    u = " ".join(re.findall(r"\(([^()]*)\)", t)); n = re.sub(r"\s*\([^()]*\)", "", t).strip().rstrip(","); n = re.sub(r", total$|, crude$", "", n); return n, u
def unit_of(code): m = re.search(r"\((?:[^()]*?)(per [^()]*)\)", W[code][0][1]); return " " + m[1] if m and "%" not in m[0] else ""
def about(code):
    n, u = split(W[code][0][1]); a = u.lower() + " " + n.lower(); return n, ("%" if "%" in u else "$" if "us$" in a or "ppp $" in a else "years" if u == "years" else ""), u
GOOD = r"life expectancy|literacy|access to|using at least|safely managed|enrol|completion|immuniz|gdp per capita|survival|with account|secure internet|using the internet|physicians|nurses|research"; BAD = r"mortality|unemploy|poverty|inflation|undernourish|stunting|wasting|suicide|homicide|out of school|slums|maternal|pm2\.5|incidence|vulnerable|open defecation|neet|not in education|adolescent fertility|death"
def way(n): return 0 if re.search(r"ratio of|gender|share of deaths|cause of death", n, re.I) else -1 if re.search(BAD, n, re.I) else 1 if re.search(GOOD, n, re.I) else 0
RATIO = re.compile(r"%|per capita|per 1|\(years\)|births per woman|per million|per person|index", re.I); DROP = re.compile(r"LCU|LULUCF|change from|Persistence|Tariff|Adjusted savings|ODA|Textiles|Broad money|by banks|nonperforming|merchandise imports|, urban|, rural|Completeness|Out-of-pocket|interest rate|PPP \(|per person employed|population 25\+|gap at|national estimate|confidence|bound|error|\bSE\b|CPIA|score|current international|deflator|adjusted net|growth|IBRD|IDA|modeled ILO estimate, |male \(|, male|, female|female \(|Women who|Men who|exchange rate|cropland|price level|annual %|DOD|PNG|debt|Net flows|quintile|Q1|Q5|lowest|highest|richest|poorest|poorer", re.I)
def newest(code, floor=2018):
    x, y0, n, r = W[code]; o = {}
    for c, v in r.items():
        for i in range(n - 1, max(-1, floor - y0 - 1), -1):
            if v[i] is not None: o[c] = (v[i], y0 + i); break
    return o
people = newest("SP.POP.TOTL"); big = [c for c in people if people[c][0] >= 1e6 and c in NAME]; gpc = newest("NY.GDP.PCAP.CD"); WBK = "World Bank, World Development Indicators"
the = lambda c: NAME[c]; The = lambda c: cap(NAME[c])
def gaps():
    g = newest("NY.GDP.MKTP.CD"); cs = [c for c in g if c in gpc and c in NAME]; a = {c: i + 1 for i, c in enumerate(sorted(cs, key=lambda c: -g[c][0]))}; b = {c: i + 1 for i, c in enumerate(sorted(cs, key=lambda c: -gpc[c][0]))}; n = len(cs); D.tested("countries compared", n)
    for c in cs:
        d = b[c] - a[c]
        if abs(d) < 25: continue
        D.add(f"gap:{c}", "gap", The(c), f"{The(c)} has the {ordinal(a[c]) + ' ' if a[c] > 1 else ''}biggest economy but ranks {ordinal(b[c])} per person" if d > 0 else f"{The(c)} looks small at {ordinal(a[c])} in total, but ranks {ordinal(b[c])} per person", f"GDP of {num(g[c][0], '$')} in {g[c][1]}, shared by {num(people[c][0]) if c in people else 'its'} people: {num(gpc[c][0], '$')} each.", {"k": "ranks", "n": n, "rows": [["Whole economy", a[c]], ["Per person", b[c]]]}, .35 + min(.5, abs(d) / 220) * (1 if c in big else .5), f"Ranked among {n} economies.", "In US dollars at market rates, so cheap countries look poorer than they feel.", WBK, "gap", scope="canada" if c == "CA" else "world", iso=c, go={"wdi": "NY.GDP.PCAP.CD"})
attempt(gaps)
use = [c for c, (x, *_ ) in W.items() if RATIO.search(x[1]) and not DROP.search(x[1]) and x[5] >= 90 and "US$" not in x[1] and x[4] >= 2019]
VAL = {}
for c in use:
    o = newest(c); o = {k: v for k, v in o.items() if k in NAME}
    if len(o) >= 80 and len({v[0] for v in o.values()}) > 40: VAL[c] = o
use = list(VAL); print(len(use), "world figures fit to compare", flush=True)
def poorrich():
    for code in use:
        n, u, full = about(code); cs = [c for c in VAL[code] if c in gpc and c in big]
        if len(cs) < 80 or re.search("gdp per capita|gni per capita", n, re.I): continue
        x = np.log10([gpc[c][0] for c in cs]); y = np.array([VAL[code][c][0] for c in cs]); r = rho(x, y); D.tested("figures checked against what income predicts", len(cs))
        if abs(r) < .55: continue
        fit = np.polyfit(x, y, 2); res = y - np.polyval(fit, x); z = oddness(res)
        for i in np.argsort(-np.abs(z))[:2]:
            c = cs[i]; pred = float(np.clip(np.polyval(fit, x[i]), y.min(), 100 if u == "%" else y.max()))
            if abs(z[i]) < 3.3 or abs(y[i] - pred) < .25 * (np.quantile(y, .9) - np.quantile(y, .1)): continue
            hist = [q for q in W[code][3][c] if q is not None]; prev = hist[-2] if len(hist) > 1 else None; iqr = np.quantile(y, .9) - np.quantile(y, .1)
            if y[i] == 0 and pred > iqr * .3 or prev is not None and abs(hist[-1] - prev) > .6 * iqr:
                D.add(f"check:{code}:{c}", "odd", The(c), f"This looks like a data error: {low(n)} of {num(float(y[i]), u)} in {the(c)}", f"The figure before it was {num(prev, u)}. Countries about as rich have around {num(pred, u)}." if prev is not None else f"Countries about as rich have around {num(pred, u)}.", {"k": "line", "x0": W[code][1], "u": u, "s": [{"n": The(c), "v": [sig(q, 3) for q in W[code][3][c]], "hi": 1}]}, .5, "Flagged because the figure is zero or leaps from the year before.", "Call the source before using it.", WBK, "check", scope="world", iso=c, go={"wdi": code}); continue
            g = way(n) * (1 if y[i] > pred else -1); near = sorted(cs, key=lambda k: abs(math.log(gpc[k][0] / gpc[c][0])))[1:5]
            D.add(f"rich:{code}:{c}", "better" if g > 0 else "worse" if g < 0 else "odd", The(c), f"{n} in {the(c)}: {num(float(y[i]), u)}{unit_of(code)}. Its income points to about {num(round(pred, -int(math.floor(math.log10(abs(pred)))) + 1) if pred else 0, u)}", f"Countries about as rich: " + ", ".join(f"{the(k)} {num(VAL[code][k][0], u)}" for k in near[:3]) + f". Figure from {VAL[code][c][1]}.", {"k": "scatter", "x": "GDP per person", "y": n, "xu": "$", "yu": u, "log": [1, 0], "ids": "iso", "p": [[sig(gpc[k][0], 3), sig(VAL[code][k][0], 3), k] for k in cs], "hi": [int(i)], "fit": [sig(float(q), 6) for q in fit]}, smooth(abs(z[i]), 4.6) * .95, f"A curve through {len(cs)} countries of a million people or more. The gap is {abs(z[i]):.1f} times the usual miss.", "Some countries guess or report late.", WBK, "wdi:" + " ".join(re.findall("[a-z]+", W[code][0][1].lower())[:2]), scope="canada" if c == "CA" else "world", iso=c, go={"wdi": code})
attempt(poorrich)
def movers():
    for code in use + ["NY.GDP.PCAP.KD"]:
        if code not in W: continue
        x, y0, n, rows_ = W[code]; name, u, full = about(code); d = {}
        for c in big:
            v = rows_.get(c)
            if not v: continue
            i = max((k for k in range(n) if v[k] is not None), default=None)
            if i is None or y0 + i < 2021 or i < 10: continue
            j = next((k for k in (i - 10, i - 9, i - 11) if 0 <= k and v[k] is not None), None)
            if j is not None: d[c] = (v[i], v[j], y0 + i, y0 + j)
        if u not in ("%", "years") and d: floor = .15 * med([v[1] for v in d.values()]); d = {c: v for c, v in d.items() if v[1] and v[1] > floor}  # from almost nothing, any rise looks enormous
        if len(d) < 60: continue
        cs = list(d); ch = np.array([d[c][0] - d[c][1] if u in ("%", "years") else (d[c][0] / d[c][1] - 1) * 100 if d[c][1] else np.nan for c in cs]); z = oddness(np.nan_to_num(ch, nan=float(np.nanmedian(ch)))); D.tested("ten-year changes", len(cs))
        for i in {int(np.nanargmax(ch)), int(np.nanargmin(ch))}:
            c = cs[i]; a, b, ya, yb = d[c]
            if abs(z[i]) < 4 or (ch[i] > 0) != (z[i] > 0): continue
            up = ch[i] > 0; g = way(name) * (1 if up else -1); s = rows_[c]; mid = [sig(med([rows_[k][t] for k in cs if rows_[k][t] is not None]), 3) if sum(rows_[k][t] is not None for k in cs) > len(cs) * .7 else None for t in range(n)]; t0 = max(0, n - 36)
            D.add(f"move:{code}:{c}", "better" if g > 0 else "worse" if g < 0 else "odd", The(c), f"{name}: no country {'rose' if up else 'fell'} more than {the(c)} in ten years", f"From {num(b, u)} in {yb} to {num(a, u)} in {ya}.", {"k": "line", "x0": y0 + t0, "u": u, "s": [{"n": The(c), "v": [sig(q, 3) for q in s[t0:]], "hi": 1}, {"n": "Middle country", "v": mid[t0:]}]}, smooth(abs(z[i]), 6) * .8, f"Ten-year change across {len(cs)} countries of a million people or more.", "A change in how a country counts can look like a real change.", WBK, "wdi:" + " ".join(re.findall("[a-z]+", W[code][0][1].lower())[:2]), scope="canada" if c == "CA" else "world", iso=c, go={"wdi": code})
attempt(movers)
KEY = ["SP.DYN.LE00.IN", "SP.DYN.TFRT.IN", "SL.UEM.TOTL.ZS", "FP.CPI.TOTL.ZG", "SP.POP.65UP.TO.ZS", "SP.DYN.IMRT.IN", "NE.TRD.GNFS.ZS", "NV.IND.MANF.ZS", "GC.DOD.TOTL.GD.ZS", "SH.XPD.CHEX.GD.ZS", "MS.MIL.XPND.GD.ZS", "EN.POP.DNST", "SP.URB.TOTL.IN.ZS", "GB.XPD.RSDV.GD.ZS", "EG.USE.ELEC.KH.PC", "NY.GDP.TOTL.RT.ZS", "SL.TLF.CACT.FE.ZS", "NE.EXP.GNFS.ZS", "AG.LND.FRST.ZS", "BX.TRF.PWKR.DT.GD.ZS", "SP.DYN.CDRT.IN", "SE.XPD.TOTL.GD.ZS", "SI.POV.GINI", "VC.IHR.PSRC.P5", "NE.CON.TOTL.ZS", "NV.AGR.TOTL.ZS"]
def records():
    for code in KEY:
        if code not in W: continue
        x, y0, n, rows_ = W[code]; name, u, full = about(code)
        for c, v in rows_.items():
            if c not in NAME: continue
            t = [(y0 + i, q) for i, q in enumerate(v) if q is not None]
            if len(t) < 25 or t[-1][0] < 2021: continue
            D.tested("country histories", 1); y, q = t[-1]; past = [p for _, p in t[:-1]]; up = q > max(past); dn = q < min(past)
            if not up and not dn:
                back = [yy for yy, p in t[:-1] if (p >= q if q > med(past) else p <= q)]
                if not back or y - back[-1] < 15: continue
                D.add(f"rec:{code}:{c}", "record", The(c), f"{name}: {the(c)} is at its {'highest' if q > med(past) else 'lowest'} since {back[-1]}", f"{num(q, u)} in {y}.", {"k": "line", "x0": y0, "u": u, "s": [{"n": The(c), "v": [sig(p, 3) for p in v], "hi": 1}]}, .3 + min(.25, (y - back[-1]) / 120) * (1 if c in big else .6), f"Checked against {len(t)} years.", "", WBK, "wdi:" + " ".join(re.findall("[a-z]+", W[code][0][1].lower())[:2]), scope="canada" if c == "CA" else "world", iso=c, go={"wdi": code}); continue
            if code in ("SP.POP.65UP.TO.ZS", "SP.URB.TOTL.IN.ZS", "EN.POP.DNST", "SP.DYN.LE00.IN") and up or code in ("SP.DYN.IMRT.IN",) and dn: sc = .22
            else: sc = .4
            g = way(name) * (1 if up else -1); D.add(f"rec:{code}:{c}", "better" if g > 0 else "worse" if g < 0 else "record", The(c), f"{name} in {the(c)} has never been {'higher' if up else 'lower'}", f"{num(q, u)} in {y}. Records start in {t[0][0]}, when it was {num(t[0][1], u)}.", {"k": "line", "x0": y0, "u": u, "s": [{"n": The(c), "v": [sig(p, 3) for p in v], "hi": 1}]}, sc + (.08 if c in big else 0) + (.12 if c == "CA" else 0), f"Checked against {len(t)} years.", "", WBK, "wdi:" + " ".join(re.findall("[a-z]+", W[code][0][1].lower())[:2]), scope="canada" if c == "CA" else "world", iso=c, go={"wdi": code})
attempt(records)
FRESH = WORLD.parent / "country"; MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
def fresh():
    """Monthly and quarterly figures from FRED and the IMF, each against its own past: is it a record, and is the past year's change out of character?"""
    import zlib; ix = json.loads((FRESH / "index.json").read_text()); good = {"cpi": -1, "jobless": -1, "exports": 1, "wui": -1}; words = {"cpi": "Inflation", "jobless": "Unemployment", "bond": "The government's 10-year borrowing rate", "short": "The three-month interest rate", "exports": "Goods exports", "imports": "Goods imports", "shares": "Share prices", "house": "House prices after inflation", "credit": "Household and business debt", "fx": "The price of a US dollar", "reer": "The currency's strength against trading partners", "reserves": "Foreign reserves", "wui": "Economic uncertainty", "rate": "The central bank's interest rate"}; n = 0; now = time.gmtime(); now = now.tm_year * 12 + now.tm_mon - 1
    for c in NAME:
        f = FRESH / "c" / f"{c}.bin"
        if not f.exists(): continue
        for k, (y, m, v) in json.loads(zlib.decompress(f.read_bytes(), -15))["s"].items():
            if k == "temp" or k not in words: continue
            step = ix["m"][k]["m"]; u = ix["m"][k]["u"]; lag = 12 // step; t0 = y * 12 + m - 1; at = max(i for i, q in enumerate(v) if q is not None); end = t0 + at * step
            if step == 12 or sum(q is not None for q in v) < (60 if step == 1 else 36) or now - end > 9: continue
            n += 1; q = v[at]; past = [p for p in v[:at] if p is not None]; pct = u == "%"; mon = lambda t: f"{MONTHS[t % 12]} {t // 12}"; val = lambda x: num(x, u) if u else f"{x:,.1f}"
            ch = [(v[i] - v[i - lag] if pct else (v[i] / v[i - lag] - 1) * 100) if i >= lag and v[i] is not None and v[i - lag] not in (None, 0) else None for i in range(at + 1)]; h = [x for x in ch[:-1] if x is not None]; name = words[k]; src = "IMF consumer prices" if k == "cpi" else "Bank for International Settlements" if k == "rate" else "FRED, Federal Reserve Bank of St. Louis"
            chart = {"k": "line", "x0": round(t0 / 12, 4), "step": step / 12, "u": u, "s": [{"n": The(c), "v": [sig(p, 3) for p in v[:at + 1]], "hi": 1}]}; own = dict(scope="canada" if c == "CA" else "world", iso=c, go={"wdi": "F." + k}); big_ = (.1 if c in big else 0) - (.2 if k == "wui" else 0); g = lambda up: {1: "better", -1: "worse", 0: "trend"}[good.get(k, 0) * (1 if up else -1)]
            if ch[-1] is not None and len(h) >= 40:
                z = float(oddness(h + [ch[-1]])[-1]); beat = sum(abs(x) < abs(ch[-1]) for x in h) / len(h)
                if abs(z) > 3.2 and beat > .97 and abs(ch[-1]) > (1 if pct else 5):
                    up = ch[-1] > 0; D.add(f"fresh:{k}:{c}", g(up), The(c), f"{name} in {the(c)} {'jumped' if up else 'dropped'} to {val(q)}, from {val(v[at - lag])} a year earlier", f"{mon(end)}. Only {(1 - beat) * 100:.0f}% of 12-month changes since {t0 // 12} were bigger." if beat < .995 else f"{mon(end)}. No 12-month change since {t0 // 12} was bigger.", chart, .42 + min(.3, abs(z) / 30) + big_ + (.12 if c == "CA" else 0), f"Compared with {len(h)} earlier 12-month changes in the same country.", "One month can be revised." if step == 1 else "Quarterly figures get revised.", src, "fresh:" + k, **own); continue
            if len(past) >= 60 and (q > max(past) or q < min(past)) and k not in ("exports", "imports", "shares", "house", "credit", "reserves"):
                up = q > max(past); D.add(f"freshrec:{k}:{c}", g(up), The(c), f"{name} in {the(c)} is the {'highest' if up else 'lowest'} since at least {t0 // 12}", f"{val(q)} in {mon(end)}. The previous {'high' if up else 'low'} was {val(max(past) if up else min(past))}.", chart, .4 + big_ + (.12 if c == "CA" else 0), f"Checked against {len(past)} earlier figures.", "The series kept here starts then, so older records are not ruled out.", src, "fresh:" + k, **own)
    D.tested("monthly country figures against their own past", n)
def yearly():
    """Rights, conflict and disease: who moved most, against every other country."""
    import zlib; ix = json.loads((FRESH / "index.json").read_text()); K = {"democracy": ("liberal democracy", 5, 1, "V-Dem, via Our World in Data"), "speech": ("freedom of expression", 5, 1, "V-Dem, via Our World in Data"), "corruption": ("clean government", 5, 1, "Transparency International, via Our World in Data"), "happy": ("life satisfaction", 5, 1, "World Happiness Report, via Our World in Data"),
        "war": ("Deaths in armed conflicts", 1, -1, "Uppsala Conflict Data Program, via Our World in Data"), "measles": ("Measles cases", 1, -1, "World Health Organization"), "cholera": ("Cholera cases", 1, -1, "WHO, via Our World in Data")}; got = {k: {} for k in K}; n = 0
    for c in NAME:
        f = FRESH / "c" / f"{c}.bin"
        if f.exists():
            for k, (y, m, v) in json.loads(zlib.decompress(f.read_bytes(), -15))["s"].items():
                if k in K: got[k][c] = (y, v)
    for k, (name, gap, good, src) in K.items():
        end = max(collections.Counter(y + len(v) - 1 for y, v in got[k].values()).items(), key=lambda x: x[1])[0]; ch = {}
        for c, (y, v) in got[k].items():
            i = end - y
            if gap <= i < len(v) and v[i] is not None and v[i - gap] is not None and (gap > 1 or max(v[i], v[i - 1]) >= 500): ch[c] = (v[i] - v[i - gap] if gap > 1 else math.log((v[i] + 50) / (v[i - 1] + 50)), v[i - gap], v[i], y, v[:i + 1])
        n += len(ch); l = sorted(ch, key=lambda c: ch[c][0])
        if len(l) < 8: continue
        z = dict(zip(ch, oddness([ch[c][0] for c in ch])))
        for c in {*l[:3], *l[-3:]}:
            d, a, b, y, v = ch[c]; up = d > 0
            if abs(z[c]) < 1.8 or abs(d) < (.12 if k in ("democracy", "speech") else 5 if k == "corruption" else .5): continue
            place = 1 + (l[::-1] if up else l).index(c); most = "No country" if place == 1 else f"Only {['', '', 'one country', 'two countries'][place]}"; own = dict(scope="canada" if c == "CA" else "world", iso=c, go={"wdi": "F." + k}); f_ = (lambda x: f"{x:.2f}") if k in ("democracy", "speech") else (lambda x: f"{x:.1f}") if k == "happy" else (lambda x: f"{x:,.0f}")
            h = f"{The(c)} {'gained' if up else 'lost'} ground on {name}: {f_(a)} to {f_(b)} in {gap} years" if gap > 1 else f"{name} in {the(c)} {'jumped' if up else 'fell'} to {f_(b)}, from {f_(a)} the year before"
            D.add(f"yr:{k}:{c}", "better" if up == (good > 0) else "worse", The(c), h, f"{end - gap} to {end}. {most} moved further {'up' if up else 'down'}.", {"k": "line", "x0": y, "u": "", "s": [{"n": The(c), "v": [sig(p, 3) for p in v], "hi": 1}]}, .42 + min(.25, abs(z[c]) / 30) + (.1 if c in big else 0) + (.12 if c == "CA" else 0), f"Compared with {len(ch)} countries.", "A score built from expert ratings, not a count." if k in ("democracy", "speech", "corruption") else "A survey answer, averaged over three years." if k == "happy" else "Reporting is patchy, and a jump can be better counting.", src, "yr:" + k, **own)
    D.tested("rights, conflict and disease figures across countries", n)
def prices():
    """World prices and the climate, each against its own past twenty years."""
    G = json.loads((FRESH / "index.json").read_text())["world"]; MO = "January February March April May June July August September October November December".split()
    for k, (name, u, y, m, v, src) in G.items():
        D.tested("world prices and climate series", 1); t = y * 12 + m - 1 + len(v) - 1; when = f"{MO[t % 12]} {t // 12}"; q = v[-1]; past = [p for p in v[:-1] if p is not None]; year = v[-13] if len(v) > 12 else None; n = re.sub(r"\s*\([^)]*\)", "", name)
        if None in (q, year) or k in ("CO2",): continue
        chg = (q / year - 1) * 100 if k != "HEAT" else 0; h = [abs(v[i] / v[i - 12] - 1) * 100 for i in range(12, len(v) - 1) if v[i] and v[i - 12]] if k != "HEAT" else []; top = q > max(past); val = num(q, u) if u else f"{q:,.4g}"
        if top or h and abs(chg) > 25 and sum(x < abs(chg) for x in h) / len(h) > .9: D.add(f"price:{k}", "record" if top else "trend", "The world", f"{n} is at its highest in at least {len(v) // 12} years" if top else f"{n} is {'up' if chg > 0 else 'down'} {abs(chg):.0f}% in a year", f"{val} in {when}." + (f" It was {num(year, u) if u else format(year, ',.4g')} a year earlier." if k != "HEAT" else ""), {"k": "line", "x0": round(y + (m - 1) / 12, 4), "step": 1 / 12, "u": u, "s": [{"n": n, "v": v, "hi": 1}]}, .55 if top else .5, f"Checked against {len(past)} earlier months.", "One month can be revised.", src, "price", scope="world")
def contracts():
    """Added from desk_contracts.py, which reads every federal contract."""
    j = json.loads((OUT / "contracts.json").read_text()); [D.tested(k, v) for k, v in j["tested"].items()]
    for f in j["f"]: D.all[f["id"]] = {"topic": j["topics"].get(f["id"], "buy"), "how": "", "w": "", "src": "", **f}
if FRESH.exists(): attempt(fresh); attempt(yearly); attempt(prices)
if (OUT / "contracts.json").exists(): attempt(contracts)
def slide():
    for code, name in [("NY.GDP.PCAP.CD", "GDP per person"), ("SP.DYN.LE00.IN", "life expectancy"), ("SP.DYN.IMRT.IN", "infant deaths"), ("MAD.PC", "GDP per person, with prices evened out")]:
        x, y0, n, r = W[code]; end = max(y for _, y in newest(code).values()); a, b = end - y0, end - 25 - y0; cs = [c for c in r if c in NAME and r[c][a] is not None and r[c][b] is not None]
        if len(cs) < 60: a -= 1; b -= 1; end -= 1; cs = [c for c in r if c in NAME and r[c][a] is not None and r[c][b] is not None]
        low_ = code == "SP.DYN.IMRT.IN"; s = 1 if low_ else -1; ra = {c: i + 1 for i, c in enumerate(sorted(cs, key=lambda c: s * r[c][a]))}; rb = {c: i + 1 for i, c in enumerate(sorted(cs, key=lambda c: s * r[c][b]))}; D.tested("rank changes", len(cs))
        for c in cs:
            d = ra[c] - rb[c]
            if abs(d) < (6 if c == "CA" else 18): continue
            hist = [sorted((s * r[k][t] for k in cs if r[k][t] is not None)).index(s * r[c][t]) + 1 if r[c][t] is not None else None for t in range(b, a + 1)]
            D.add(f"slide:{code}:{c}", "worse" if d > 0 else "better", The(c), f"{The(c)} {'slipped' if d > 0 else 'climbed'} from {ordinal(rb[c])} to {ordinal(ra[c])} on {name}", f"Rank among the same {len(cs)} countries, {end - 25} to {end}. 1st is best.", {"k": "line", "x0": end - 25, "u": "rank", "flip": 1, "s": [{"n": The(c), "v": hist, "hi": 1}]}, .4 + min(.35, abs(d) / 130) + (.15 if c == "CA" else 0) - (0 if c in big else .2), "Only countries with figures in both years are ranked, so newcomers do not move anyone.", "A falling rank can mean others grew faster, not that things got worse.", WBK if code != "MAD.PC" else "Maddison Project 2023, via Our World in Data", "slide", scope="canada" if c == "CA" else "world", iso=c, go={"wdi": code})
attempt(slide)
def together():
    cs = [c for c in gpc if c in big]; inc = np.log10([gpc[c][0] for c in cs]); X = np.full((len(use), len(cs)), np.nan)
    for i, k in enumerate(use):
        for j, c in enumerate(cs):
            if c in VAL[k]: X[i, j] = VAL[k][c][0]
    keep = [i for i in range(len(use)) if np.isfinite(X[i]).sum() >= 85]; X = X[keep]; ks = [use[i] for i in keep]; words = [set(re.findall(r"[a-z]{4,}", split(W[k][0][1])[0].lower())) - {"total", "population", "rate", "people", "aged", "ages", "percent"} | ({"trade"} if re.search("trade|export|import", W[k][0][1], re.I) else set()) for k in ks]; topic = [W[k][0][2] for k in ks]
    def matrix(X):
        R = np.full_like(X, 0); G = np.isfinite(X)
        for i in range(len(X)):
            g = G[i]; r = ranks(X[i][g]); Z = np.column_stack([np.ones(g.sum()), inc[g], inc[g] ** 2]); r = r - Z @ np.linalg.lstsq(Z, r, rcond=None)[0]; R[i][g] = (r - r.mean()) / (r.std() or 1)
        N = G.astype(float) @ G.T.astype(float); return R @ R.T / np.maximum(N, 1), N
    P, N = matrix(X); S = X.copy(); [rng.shuffle(S[i]) for i in range(len(S))]; Q, _ = matrix(S); iu = np.triu_indices(len(ks), 1); fine = N[iu] >= 80; D.tested("pairs of world figures", fine.sum()); D.counts["false alarms when the same figures were shuffled"] = D.counts.get("false alarms when the same figures were shuffled", 0) + int((np.abs(Q[iu][fine]) > .5).sum()); hits = []
    for i, j in zip(*iu):
        if N[i, j] < 80 or not .5 < abs(P[i, j]) < .88 or topic[i] == topic[j] or words[i] & words[j]: continue
        hits.append((abs(P[i, j]), i, j))
    hits.sort(reverse=True); print("linked pairs of world figures:", len(hits), "of", int(fine.sum())); rich = inc > np.median(inc); used = collections.Counter(); made = 0
    for p, i, j in hits:
        if used[i] >= 2 or used[j] >= 2 or made >= 40: continue
        a, b = ks[i], ks[j]; g = np.isfinite(X[i]) & np.isfinite(X[j]); x, y = X[i][g], X[j][g]; sgn = 1 if P[i, j] > 0 else -1; half = [without(x[rich[g] == h], y[rich[g] == h], inc[g][rich[g] == h]) for h in (True, False)]; ok2 = all(h * sgn > .2 for h in half)
        (xa, ya, na, ra), (xb, yb, nb, rb) = W[a], W[b]; dx, dy, lead, lag = [], [], [], []
        for c in np.array(cs)[g]:
            A = lambda t: ra[c][t - ya] if c in ra and 0 <= t - ya < na else None; B = lambda t: rb[c][t - yb] if c in rb and 0 <= t - yb < nb else None
            t1, t0 = 2021, 2009; q = [next((f(t) for t in (T, T - 1, T + 1, T - 2) if f(t) is not None), None) for f, T in ((A, t1), (A, t0), (B, t1), (B, t0))]
            if None not in q: dx.append(q[0] - q[1]); dy.append(q[2] - q[3])
        moved = rho(dx, dy) * sgn if len(dx) >= 50 else None
        na_, nb_ = about(a), about(b); f = oddness(ranks(y) * 1.0 - ranks(x) * sgn); far = np.argsort(-np.abs(f))[:2]; names_ = [cs[k] for k in np.where(g)[0]]
        checks = [["Shows up across countries", 1], ["Still there after allowing for income", 1], ["Holds in rich and poor countries separately", int(ok2)]] + ([["When one changed, the other changed too", int(moved > .2)]] if moved is not None else []); sc = sum(c[1] for c in checks) / 4
        D.add(f"link:{a}:{b}", "link", "The world", f"Countries with more {low(na_[0])} tend to have {'more' if sgn > 0 else 'less'} {low(nb_[0])}" if not re.search(r"^(ratio|share|age|life)", na_[0], re.I) else f"{na_[0]} and {low(nb_[0])} move {'together' if sgn > 0 else 'in opposite directions'}", f"{len(x)} countries. {The(names_[far[0]])} and {the(names_[far[1]])} break the pattern most.", {"k": "scatter", "x": na_[0], "y": nb_[0], "xu": na_[1], "yu": nb_[1], "ids": "iso", "p": [[sig(u_, 3), sig(v_, 3), c] for u_, v_, c in zip(x, y, names_)], "hi": [int(k) for k in far]}, .2 + p * .45 * (.5 + sc / 2) + sc * .25, checks=checks, w="Passing these tests is a lead, not proof. Something not measured here could be driving both.", src=WBK, topic="link:" + topic[i], scope="world", go={"wdi": a}); used[i] += 1; used[j] += 1; made += 1
attempt(together)
def regions():
    snap = json.loads((WORLD / "regions.json").read_text()); listed = json.loads((HERE / "collector/shapes/states-list.json").read_text()); iso = {f["properties"]["name"]: f["properties"].get("iso") for f in json.loads((HERE / "collector/shapes/countries-far.json").read_text())["features"] if f["properties"].get("name")}; by = collections.defaultdict(list)
    for i, l in enumerate(listed): by[l[2]].append(i)
    for k, m in snap["m"].items():
        if k in ("pop", "density", "hdi", "rooms", "beds"): continue
        for c, idx in by.items():
            v = [(m["v"][i], listed[i][0]) for i in idx if m["v"][i] is not None]; vals = {}
            for x, n in v: vals.setdefault(x, n)
            if len(vals) < 5 or not iso.get(c): continue
            v = sorted(((x, n) for x, n in vals.items()), reverse=True); D.tested("regions inside countries", len(v)); (hi, hn), (lo, ln) = v[0], v[-1]; r = hi / lo if lo > 0 else None; z = oddness([x for x, _ in v]); i = int(np.argmax(np.abs(z))); C_ = c.replace("People's Republic of ", "").replace("United States of America", "the United States")
            sc = .3 + (min(.3, math.log(r) / 6) if r and r > 1 else 0); out = abs(z[i]) > 4
            D.add(f"reg:{k}:{c}", "gap", cap(C_), f"{m['n']} in {C_}: {num(hi, m['u'])} in {hn}, {num(lo, m['u'])} in {ln}" if not out else f"{v[i][1]} is far out of line with the rest of {C_} on {low(m['n'])}", f"{num(v[i][0], m['u'])}, against {num(med([x for x, _ in v]), m['u'])} in the middle region." if out else f"The middle region has {num(med([x for x, _ in v]), m['u'])}. Each dot is a region.", {"k": "strip", "v": [sig(x, 3) for x, _ in v], "names": [n for _, n in v], "hi": i if out else 0, "u": m["u"]}, sc + (.12 if out else 0), f"{len(v)} regions with their own figure.", "Newest figure for each region, so years can differ a little." if m["s"] == "oecd" else "From household surveys. The newest one can be years old.", {"oecd": "OECD regional database", "dhs": "The DHS Program", "wd": "Wikidata"}[m["s"]], "reg:" + k, scope="canada" if c == "Canada" else "world", iso=iso[c], go={"region": k})
attempt(regions)
def junk():
    """A planet for every statistic: what a hunt like this turns up when nothing is there."""
    T = {"Mercury": .2408, "Venus": .6152, "Mars": 1.8808, "Jupiter": 11.862, "Saturn": 29.457, "Uranus": 84.02, "Neptune": 164.8}; R = {"Mercury": .387, "Venus": .723, "Mars": 1.524, "Jupiter": 5.203, "Saturn": 9.537, "Uranus": 19.19, "Neptune": 30.07}; L0 = {"Mercury": 252.25, "Venus": 181.98, "Mars": 355.43, "Jupiter": 34.35, "Saturn": 50.08, "Uranus": 314.06, "Neptune": 304.35}; best = None; n = 0
    def far(p, y): t = y + .5 - 2000; a, e = math.radians(L0[p] + 360 * t / T[p]), math.radians(100.46 + 360 * t); return math.hypot(R[p] * math.cos(a) - math.cos(e), R[p] * math.sin(a) - math.sin(e))
    for code, (x, y0, k, r) in W.items():
        v = r.get("CA")
        if not v or DROP.search(x[1]) and "growth" not in x[1]: continue
        t = [(y0 + i, q) for i, q in enumerate(v) if q is not None]
        if len(t) < 30: continue
        ys = [a for a, _ in t]; q = [b for _, b in t]
        for p in ("Mars", "Jupiter", "Saturn", "Venus"):
            n += 1; d = [far(p, y) for y in ys]; c = corr(d, q); h = len(t) // 2
            if best is None or abs(c) > abs(best[0]): best = (c, p, code, ys, q, d)
    c, p, code, ys, q, d = best; name, u, _ = about(code); D.tested("planets against Canada's statistics", n)
    D.add("junk:planets", "junk", "Canada", f"When {p} is {'farther from' if c > 0 else 'closer to'} Earth, Canada has more {low(name)}", f"The match is strong: {abs(c):.2f} out of 1. It is also nonsense. The search tried {n:,} planet and statistic pairs and this is the luckiest one, which is why links here have to pass several tests.", {"k": "scatter", "x": f"Distance to {p}, in Sun distances", "y": name, "xu": "", "yu": u, "ids": "names", "names": [str(y) for y in ys], "p": [[sig(a, 3), sig(b, 3)] for a, b in zip(d, q)], "hi": []}, .56, "Try enough pairs and some will line up by luck.", "", "World Bank, and planet positions from simple circular orbits", "junk", scope="canada")
attempt(junk)

# ============ out ============
print("total", len(D.all), D.counts); D.stamp(old("sentience")); F = list(D.all.values()); S = lambda *s: [f for f in F if f["scope"] in s]
def keep(items, n): return D.ranked(items, n)
tor = keep(S("toronto"), 140); can = keep(S("canada"), 70); wor = keep([f for f in S("world") if f.get("iso") in big or not f.get("iso")], 110)
have = {f["id"] for f in tor + can + wor}; hoodmore = [f for f in F if f.get("hood") and f["id"] not in have]
dump(OUT / "sentience.json", D.file(tor + can + wor, hoods=H, hoodIds=HID, names={c: n for c, n in NAME.items()}))
for c in NAME:
    l = keep([f for f in F if f.get("iso") == c], 16)
    if l: dump(OUT / "c" / f"{c}.json", D.file(l))
print("sentience.json", (OUT / "sentience.json").stat().st_size, "bytes;", len(list((OUT / "c").glob("*.json"))), "country files")
