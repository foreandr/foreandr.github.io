"""Digs under the news desk: the jail check, run on the whole city. No AI.

A neighbourhood total can hide the real story, which is often one address or one kind of place. So this asks
Toronto police's open files, one record per offence, three questions for every offence type:
 spot   did one mapped point take off, compared with its own earlier years and with the city?
 place  did one kind of place (jails, parking lots, schools) move against the city?
 kind   did one exact offence inside the category move against the rest?
Run: python collector/leads.py OUT.json
Each lead carries its yearly counts and the exact query, so the numbers can be asked for again.
The newest full year is judged against the four before it. Chance is a Poisson test, times the number of tests run.
"""
import json, math, sys, time, urllib.parse
from desk import fetch
FILES = {"ASSAULT": "Assault", "AUTOTHEFT": "Auto_Theft", "BREAKENTER": "Break_and_Enter", "ROBBERY": "Robbery", "THEFTFROMMV": "Theft_From_Motor_Vehicle", "BIKETHEFT": "Bicycle_Thefts", "THEFTOVER": "Theft_Over"}
ROOT = "https://services.arcgis.com/S9th0jAJ7bqgIRjw/arcgis/rest/services/{}_Open_Data/FeatureServer/0/query?"
Y = time.gmtime().tm_year - 1; YS = list(range(Y - 5, Y + 1)); tests = 0

def ask(k, by, where="1=1", having=None):
    out, at = [], 0
    while True:
        q = {"where": f"({where}) AND OCC_YEAR IN ({','.join(repr(str(y)) for y in YS)})", "groupByFieldsForStatistics": ",".join(by), "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}]), "orderByFields": ",".join(by), "resultOffset": at, "resultRecordCount": 2000, "f": "json"}
        if having: q["having"] = having
        for t in range(4):
            try: r = json.loads(fetch(ROOT.format(FILES[k]) + urllib.parse.urlencode(q), 90)); break
            except Exception:
                if t == 3: raise
                time.sleep(3 * t + 2)
        if "error" in r: raise RuntimeError(r["error"])
        f = [x["attributes"] for x in r["features"]]; out += f; at += len(f)
        if not f or not r.get("exceededTransferLimit"): return out
def tail(n, m):
    """Chance of n or more when m are expected."""
    if n <= m: return 1.0
    t = math.exp(-m + n * math.log(m) - math.lgamma(n + 1)); s, i = t, n
    while t > s * 1e-12 and i < n + 2000: i += 1; t *= m / i; s += t
    return min(1.0, s)
def series(rows, key):
    o = {}
    for r in rows: o.setdefault(tuple(r[c] for c in key), {}).setdefault(int(r["OCC_YEAR"]), 0); o[tuple(r[c] for c in key)][int(r["OCC_YEAR"])] += r["n"]
    return {k: [v.get(y, 0) for y in YS] for k, v in o.items()}
def judge(kind, k, name, v, city, **more):
    """More than expected, if this place had simply followed the city. Expected is padded, so tiny bases cannot win."""
    global tests; tests += 1
    base = sum(v[1:-1]) / 4; follow = city[-1] / (sum(city[1:-1]) / 4); m = max(base, max(v[1:-1]) * .8, 3) * max(follow, .8); n = v[-1]
    if n < 25 or n < 1.6 * m: return
    leads.append({"kind": kind, "crime": k, "what": name, "years": YS, "counts": v, "city": city, "expected": round(m, 1), "times": round(n / m, 2), "chance": tail(n, m), **more})
leads = []; failed = []
def main():
    for k in FILES:
        try:
            city = series(ask(k, ["OCC_YEAR"]), [])[()]
            for (t,), v in series(ask(k, ["LOCATION_TYPE", "OCC_YEAR"]), ["LOCATION_TYPE"]).items(): judge("place", k, t, v, city, query={"file": FILES[k], "where": f"LOCATION_TYPE='{t}'"})
            O = "PRIMARY_OFFENCE" if k == "BIKETHEFT" else "OFFENCE"
            for (t,), v in series(ask(k, [O, "OCC_YEAR"]), [O]).items(): judge("kind", k, t, v, city, query={"file": FILES[k], "where": f"{O}='{t}'"})
            P = ["LONG_WGS84", "LAT_WGS84"]; hot = series(ask(k, P + ["OCC_YEAR"], having="COUNT(OBJECTID)>=5"), P)
            for (x, y), v in hot.items():
                if not x or not y or v[-1] < 25: continue
                w = f"LONG_WGS84 BETWEEN {x - 1e-6} AND {x + 1e-6} AND LAT_WGS84 BETWEEN {y - 1e-6} AND {y + 1e-6}"; full = series(ask(k, ["OCC_YEAR"], w), []).get((), v)
                n = len(leads); judge("spot", k, "", full, city, at=[round(y, 5), round(x, 5)], query={"file": FILES[k], "where": w})
                if len(leads) > n:
                    top = lambda c: [[r[c], r["n"]] for r in sorted(ask(k, [c], w + f" AND OCC_YEAR='{Y}'"), key=lambda r: -r["n"])[:4]]
                    leads[-1].update(what=(top("LOCATION_TYPE") or [["?"]])[0][0], places=top("LOCATION_TYPE"), offences=top(O), hood=(top("NEIGHBOURHOOD_158") or [["?"]])[0][0], months=top("OCC_MONTH"))
        except Exception as e: failed.append(k); print("missed", k, repr(e)[:160])
    for l in leads: l["chance"] = min(1.0, l["chance"] * tests)
    good = sorted((l for l in leads if l["chance"] < .001), key=lambda l: -l["times"] * math.log(l["counts"][-1]))
    json.dump({"made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "tests": tests, "missed": failed, "source": "Toronto Police Service open data", "leads": good}, open(sys.argv[1], "w"), indent=1)
    print(tests, "tests,", len(good), "leads")
    for l in good: print(l["kind"], l["crime"], l["what"], l.get("hood", ""), l.get("at", ""), l["counts"], "x", l["times"], f"{l['chance']:.1g}", l.get("offences", "")[:3] if l.get("offences") else "")
if __name__ == "__main__": main()
