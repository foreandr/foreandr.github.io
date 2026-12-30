"""Builds Erratum: packs every retraction for the page, and hunts through them for stories. No AI.
Run: python collector/science.py RAW OUT DESK     (RAW comes from science_get.py; needs numpy, networkx, scipy)
OUT gets the page's files, DESK gets erratum.json for the news desk.
People are never named. Authors arrive as scrambled numbers and are only used to count who shares papers."""
import collections, csv, datetime as dt, gzip, hashlib, itertools, json, math, re, sys
from pathlib import Path
import numpy as np, networkx as nx
sys.path.insert(0, str(Path(__file__).parent)); from desk import *; from pack import points, var, squeeze
RAW, OUT, DESK = map(Path, sys.argv[1:4]); (OUT / "p").mkdir(parents=True, exist_ok=True); csv.field_size_limit(10**9); C = collections.Counter
D = Desk("erratum"); TODAY = dt.date.today(); LAST = TODAY.year - 1; WIN = range(LAST - 10, LAST)          # ten years of papers, stopping two years back so late retractions are counted fairly
load = lambda n: json.load(gzip.open(RAW / f"{n}.json.gz")); SRC, INST, FUND = load("sources"), load("institutions"), load("funders"); T = json.loads((RAW / "totals.json").read_text())
WORK = {w["doi"]: w for w in json.loads(gzip.open(RAW / "works.json.gz", "rt").read()) if w["doi"]}
for d in (SRC, INST, FUND):
    for o in d.values(): o["n"] = sum(o["y"].get(str(y), [0])[0] for y in WIN)
RWS = "Retraction Watch database (Crossref)"; OA = "OpenAlex"; BOTH = RWS + " and " + OA
KINDSOF = [("Fake or rigged", r"Paper Mill|Compromised Peer Review|Fake Peer Review|Rogue Editor|Computer-Aided|Concerns/Issues about Peer Review|Hoax|Randomly Generated|Third Party Involvement|Sabotage"),
           ("Misconduct", r"Falsification|Fabrication|Misconduct|Manipulation of|Salami|Ethical Violations by Author"),
           ("Bad data or images", r"in Image|about Image|of Image|about Data|Unreliable Data|Original Data|Duplication of Data|Cites Retracted"),
           ("Copied", r"Plagiarism|Duplication of"), ("No consent or approval", r"IRB|Consent|Copyright|Authorship|Conflict of Interest|Permission|Legal"),
           ("Honest error or shaky results", r"^Error|;\s*Error|Unreliable Results|Contamination|Results Not Reproducible|about Results")]
def group(r):
    for i, (_, p) in enumerate(KINDSOF):
        if re.search(p, r): return i
    return len(KINDSOF)
BENIGN = re.compile(r"Retract and Replace|Temporary Removal|Error by Journal/Publisher|Withdrawn to Publish|Nonpayment of Fees|Withdrawal")
def date(s):
    try: m, d, y = map(int, s.split()[0].split("/")); return dt.date(y, m, d)
    except Exception: return None
rows, other = {}, []
for r in csv.DictReader(open(RAW / "rw.csv", encoding="utf-8", errors="replace")):
    r["r"], r["o"] = date(r["RetractionDate"]), date(r["OriginalPaperDate"]); r["doi"] = r["OriginalPaperDOI"].strip().lower() if r["OriginalPaperDOI"].startswith("10.") else ""
    if not r["r"] or r["r"] > TODAY: continue
    if r["RetractionNature"] != "Retraction": other.append(r); continue
    k = r["doi"] or r["Record ID"]
    if k not in rows or r["r"] < rows[k]["r"]: rows[k] = r
back = {o["doi"] for o in other if o["RetractionNature"] == "Reinstatement" and o["doi"]}
P = sorted((r for k, r in rows.items() if k not in back), key=lambda r: (r["r"], r["Record ID"])); N = len(P); print(N, "retractions,", len(back), "reinstated left out")
NAME = {"US": "United States", "GB": "United Kingdom", "KR": "South Korea", "RU": "Russia", "IR": "Iran", "TW": "Taiwan", "VN": "Vietnam", "SY": "Syria", "CZ": "Czech Republic", "TR": "Turkey", "HK": "Hong Kong", "MO": "Macau"}
for l in json.loads(fetch("https://api.worldbank.org/v2/country?format=json&per_page=400"))[1]:
    if l["region"]["value"] != "Aggregates": NAME.setdefault(l["iso2Code"], {"Egypt, Arab Rep.": "Egypt", "Yemen, Rep.": "Yemen", "Slovak Republic": "Slovakia", "Kyrgyz Republic": "Kyrgyzstan", "Lao PDR": "Laos", "Venezuela, RB": "Venezuela", "Brunei Darussalam": "Brunei", "Gambia, The": "Gambia", "Congo, Dem. Rep.": "DR Congo", "Congo, Rep.": "Congo"}.get(l["name"], l["name"]))
ISO = {v.lower(): k for k, v in NAME.items()}; ISO.update({"türkiye": "TR", "turkiye": "TR", "uk": "GB", "usa": "US", "viet nam": "VN", "russian federation": "RU", "czechia": "CZ", "palestine": "PS", "ivory coast": "CI", "macao": "MO"})
class Names:
    def __init__(s): s.ix, s.v = {}, []
    def __call__(s, k, v=None):
        if k not in s.ix: s.ix[k] = len(s.v); s.v.append(v if v is not None else k)
        return s.ix[k]
J, PUB, IN, FU, FI, LA, RE = (Names() for _ in range(7)); FI("Unknown", ["Unknown", 0]); ctot = lambda c: sum(T["authorships.countries"][str(y)].get(c, 0) for y in WIN); ftot = lambda f: sum(T["primary_topic.field.id"][str(y)].get(f, 0) for y in WIN)
clean = lambda s: re.sub(r"\s+", " ", s or "").strip(); skipinst = lambda i: INST[i]["type"] in ("government", "funder") or INST[i].get("is_super_system")
for i, r in enumerate(P):
    w = WORK.get(r["doi"]); r["w"] = w; r["i"] = i; r["y"] = r["o"].year if r["o"] else (int(w["d"][:4]) if w else r["r"].year); r["lag"] = max(0, (r["r"] - r["o"]).days) if r["o"] else -1
    r["why"] = [x.strip() for x in r["Reason"].split(";") if x.strip()]; r["g"] = group(r["Reason"]); r["ok"] = bool(BENIGN.search(r["Reason"])); pub = clean(r["Publisher"]).split(" - ")[0].split(" (")[0] or "Unknown"; pub = {"Springer": "Springer Nature", "Institute of Electrical and Electronics Engineers": "IEEE"}.get(pub, pub)
    s = SRC.get(w["j"]) if w else None; r["J"] = J(w["j"] if s else clean(r["Journal"]).lower(), [s["display_name"], PUB(pub), s["n"]] if s else [clean(r["Journal"]) or "Unknown", PUB(pub), 0]); r["pub"] = pub
    r["L"] = [LA(c, [c, NAME.get(c, c), ctot(c)]) for c in dict.fromkeys(ISO.get(x.strip().lower(), "") for x in r["Country"].split(";")) if c]
    r["F"] = FI(w["f"], [w["f"], ftot(w["f"])]) if w and w["f"] else 0
    r["I"] = [IN(k, [INST[k]["display_name"], INST[k]["country_code"] or "", INST[k]["n"], INST[k].get("city") or ""]) for k in w["i"] if k in INST and not skipinst(k)][:40] if w else []
    r["M"] = [FU(k, [FUND[k]["display_name"], FUND[k]["country_code"] or "", FUND[k]["n"]]) for k in w["m"] if k in FUND] if w else []
    r["after"] = sum(n for y, n in w["y"].items() if int(y) > r["r"].year) if w else 0; r["c"] = w["c"] if w else 0
DAY0 = dt.date(1970, 1, 1); flat = lambda k: [x for r in P for x in r[k]]
for r in P: r["R"] = [RE(x) for x in r["why"]]
def common_first(t, k, keep=0):
    """Number things by how common they are, so the ids that turn up most take one byte."""
    n = C(flat(k) if isinstance(P[0][k], list) else (r[k] for r in P)); order = list(range(keep)) + sorted(range(keep, len(t.v)), key=lambda i: -n[i]); new = {o: i for i, o in enumerate(order)}
    t.v = [t.v[o] for o in order]; t.ix = {q: new[i] for q, i in t.ix.items()}
    for r in P: r[k] = [new[i] for i in r[k]] if isinstance(r[k], list) else new[r[k]]
for t, k, keep in ((LA, "L", 0), (IN, "I", 0), (FU, "M", 0), (RE, "R", 0), (J, "J", 0), (FI, "F", 1)): common_first(t, k, keep)
def pack(path, cols):
    """Columns of whole numbers. mode 1: stored as changes (sorted columns). mode 0: as they are."""
    o = []
    for mode, c in cols:
        b = bytearray()
        for x in ([a - q for a, q in zip(c, [0] + c[:-1])] if mode else c):
            assert x >= 0
            while x > 127: b.append(x & 127 | 128); x >>= 7
            b.append(x)
        o.append((mode, len(c), bytes(b)))
    import struct; (OUT / path).write_bytes(squeeze(struct.pack("<I", len(o)) + b"".join(struct.pack("<III", len(b), n, m) for m, n, b in o) + b"".join(b for _, _, b in o)))
one = lambda k: (0, [r[k] for r in P])
pack("a.bin", [(1, [(r["r"] - DAY0).days + 100000 for r in P]), (0, [r["lag"] + 1 for r in P]), one("g"), one("after")])                    # all the first screen draws
pack("b.bin", [one("F"), one("J"), *[(0, [len(r[k]) for r in P]) for k in "LIMR"], *[(0, flat(k)) for k in "LIMR"]])              # the rest, right behind it
def tally(k, table):
    n = C(x for r in P if r["y"] in WIN and not r["ok"] for x in (set(r[k]) if isinstance(r[k], list) else [r[k]]))
    for i, v in enumerate(table.v): v.append(n[i])          # last number: retracted papers from the same ten years
for k, t in (("J", J), ("I", IN), ("M", FU), ("F", FI), ("L", LA)): tally(k, t)
for b in range(0, N, 1000): dump(OUT / "p" / f"{b // 1000}.json", [[clean(r["Title"])[:220], r["OriginalPaperDOI"].strip() if r["doi"] else "", r["RetractionDOI"].strip() if r["RetractionDOI"].startswith("10.") else ""] for r in P[b:b + 1000]])
h = sorted((hashlib.sha1(r["doi"].encode()).digest()[:5], r["i"]) for r in P if r["doi"]); (OUT / "d.bin").write_bytes(b"".join(a + i.to_bytes(3, "big") for a, i in h))

# ---- who shares retracted papers with whom ----
G = C(); deg = C()
def kin(a, b): la, lb = [[x.rsplit("/", 1)[-1] for x in INST[k]["lineage"] or []] for k in (a, b)]; return a in lb or b in la
for r in P:
    x = sorted({k for k in (r["w"]["i"] if r["w"] else []) if k in INST and not skipinst(k) and INST[k]["type"] in ("education", "healthcare", "facility", "company")}) if not r["ok"] else []
    if len(x) <= 15: deg.update(x); G.update(itertools.combinations(x, 2))
E = [(a, b, n) for (a, b), n in G.items() if n >= 8 and not kin(a, b)]; g = nx.Graph(); g.add_weighted_edges_from([(a, b, math.sqrt(n)) for a, b, n in E]); big = [c for c in nx.connected_components(g) if len(c) >= 3]; g = g.subgraph(set().union(*big)).copy()
pos = nx.spring_layout(g, k=2.1 / math.sqrt(len(g)), iterations=400, seed=4, weight="weight"); A = np.array([pos[n] for n in g]); A = A - np.median(A, 0); rad = np.hypot(*A.T); A *= (np.minimum(rad, np.quantile(rad, .97) * 1.05) / np.maximum(rad, 1e-9))[:, None]; order = list(g); at = {n: k for k, n in enumerate(order)}
B = nx.betweenness_centrality(g); dump(OUT / "net.json", {"n": [[IN.ix[k], deg[k], round(float(x) * 1000), round(float(y) * 1000)] for k, (x, y) in zip(order, A)], "e": [[at[a], at[b], n] for a, b, n in E if a in at and b in at]}); print("network", len(g), "places", len(E), "links")
ap = C(); mem = {}
for r in P:
    a = sorted(set(r["w"]["a"])) if r["w"] and not r["ok"] else []
    if 1 < len(a) <= 25: ap.update(itertools.combinations(a, 2))
ag = nx.Graph([k for k, n in ap.items() if n >= 5]); groups = []
for s in nx.connected_components(ag):
    if len(s) < 5: continue
    ps = [r for r in P if r["w"] and len(s & set(r["w"]["a"])) >= 2]
    if len(ps) < 15: continue
    ic, lc, fc = C(x for r in ps for x in set(r["I"])), C(x for r in ps for x in r["L"]), C(r["F"] for r in ps if r["F"]); groups.append({"people": len(s), "rows": [r["i"] for r in ps], "at": ic.most_common(1)[0][0] if ic else -1, "L": [x for x, _ in lc.most_common(4)], "F": fc.most_common(1)[0][0] if fc else 0, "y": [min(r["y"] for r in ps), max(r["y"] for r in ps)], "g": C(r["g"] for r in ps).most_common(1)[0][0]})
groups.sort(key=lambda x: -len(x["rows"])); print(len(groups), "groups")

# ---- still cited ----
live = [r for r in P if r["w"] and not r["ok"]]; YRS = list(range(2012, TODAY.year + 1)); cited = [sum(r["w"]["y"].get(str(y), 0) for r in live if r["r"].year < y) for y in YRS]; zombies = sorted(live, key=lambda r: -r["after"])[:300]
recent = lambda r: r["w"]["y"].get(str(LAST), 0) if r["r"].year < LAST else 0
# ---- early warning, tested on the past ----
byj = {}
for r in P:
    if r["w"] and r["w"]["j"] in SRC and not r["ok"]: byj.setdefault(r["w"]["j"], []).append((r["y"], r["r"].year))
def scan(t):
    o = []
    for k, s in SRC.items():
        q = lambda y: s["y"].get(str(y), [0])[0]
        if s["type"] != "journal" or q(t) < 100 or q(t - 2) < 30: continue
        l = byj.get(k, []); o.append((k, q(t) / q(t - 2), sum(1 for _, y in l if y <= t), sum(1 for p, y in l if t < y <= t + 4 and t - 3 <= p <= t + 3), sum(q(y) for y in range(t - 3, t + 4))))
    return o
MEMO = RAW / "real.json"; REAL = json.loads(MEMO.read_text()) if MEMO.exists() else {}
def real(ids, y):
    """Articles with a reference list, so a year of conference abstracts does not look like growth."""
    import urllib.parse
    miss = [k for k in ids if f"{k}:{y}" not in REAL]
    for b in range(0, len(miss), 80):
        q = json.loads(fetch("https://api.openalex.org/works?" + urllib.parse.urlencode({"filter": f"primary_location.source.id:{'|'.join(miss[b:b + 80])},publication_year:{y},type:article|review,referenced_works_count:>4", "group_by": "primary_location.source.id"}))); got = {g["key"].rsplit("/", 1)[-1]: g["count"] for g in q["group_by"]}
        for k in miss[b:b + 80]: REAL[f"{k}:{y}"] = got.get(k, 0)
    return {k: REAL[f"{k}:{y}"] for k in ids}
def flagged(s, t):
    """Doubled in two years, counting real articles only, with two or more retractions and a rate above the ordinary."""
    c = [j for j in s if j[2] >= 2 and j[1] >= 1.5]; ids = [j[0] for j in c]; a, b, z = real(ids, t), real(ids, t - 2), real(ids, t - 4); o = []
    for j in c:
        n = sum(SRC[j[0]]["y"].get(str(y), [0])[0] for y in range(t - 5, t + 1))
        if a[j[0]] >= 100 and b[j[0]] >= 30 and a[j[0]] >= 2 * b[j[0]] and a[j[0]] >= 1.5 * z[j[0]] and j[2] / max(1, n) > 5e-4: o.append((j[0], a[j[0]] / b[j[0]], *j[2:], [z[j[0]], b[j[0]], a[j[0]]]))
    return o
hit = lambda j: j[3] >= 20 and j[3] / j[4] > .01; test = []
for t in range(2016, LAST - 3): s = scan(t); f = flagged(s, t); test.append([t, sum(map(hit, f)), len(f), sum(map(hit, s)), len(s)])
now = sorted(flagged(scan(LAST), LAST), key=lambda j: -j[1] * math.log(1 + j[2])); MEMO.write_text(json.dumps(REAL)); fh, fn, ah, an = (sum(x[i] for x in test) for i in (1, 2, 3, 4)); lift = (fh / fn) / (ah / an); print("early warning", fh, fn, ah, an, round(lift, 1), "now", len(now))
WATCH = [[SRC[j[0]]["display_name"], SRC[j[0]]["host_organization_name"] or "", round(j[1], 1), j[2], j[-1], J.ix.get(j[0], -1)] for j in now]
# ---- flagged and left hanging ----
done = {r["doi"] for r in P}; EOC = [o for o in other if o["RetractionNature"] == "Expression of concern" and o["doi"] and o["doi"] not in done]; stale = [o for o in EOC if (TODAY - o["r"]).days > 5 * 365]
top5 = lambda k, skip=(): [[i, n] for i, n in C(x for r in P for x in (set(r[k]) if isinstance(r[k], list) else [r[k]]) if x not in skip).most_common(5)]
table = lambda t: ["\n".join(str(v[0]).replace("\n", " ") for v in t.v)] + [[v[c] for v in t.v] for c in range(1, len(t.v[0]))]
dump(OUT / "core.json", {"made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "n": N, "newest": str(P[-1]["r"]), "win": [WIN[0], WIN[-1]], "kinds": [k for k, _ in KINDSOF] + ["Not explained or other"], "F": FI.v, "L": LA.v, "top": {"F": top5("F", (0,)), "L": top5("L"), "M": top5("M")}, "Mn": [[i, FU.v[i][0]] for i, _ in top5("M")], "last": cited[-2], "lastY": YRS[-2]})
dump(OUT / "rest.json", {"J": table(J), "P": PUB.v, "I": table(IN), "M": table(FU), "R": RE.v, "groups": groups, "still": {"y": YRS, "v": cited, "rows": [r["i"] for r in zombies], "last": [recent(r) for r in zombies], "t": [clean(r["Title"])[:160] for r in zombies]}, "watch": {"now": WATCH, "test": test, "y": [LAST - 4, LAST - 2, LAST]}})

# ================= the hunt =================
rate = lambda n, t: n / t * 1e4; W10 = f"Papers published {WIN[0]} to {WIN[-1]}."; FLAG = "A retraction is not proof of fraud. Some are honest errors, and places that check harder retract more."
yr = C(r["r"].year for r in P); fresh = [r for r in P if (TODAY - r["r"]).days <= 120]
D.add("still", "worse", "Every field", f"Scientists cited already-retracted papers {cited[YRS.index(LAST)]:,} times in {LAST}", f"That is up from {cited[YRS.index(LAST - 6)]:,} in {LAST - 6}.", {"k": "line", "x0": YRS[0], "u": "citations", "s": [{"n": "Citations", "v": cited[:-1], "hi": 1}]}, .97, "Counts citations from the year after each retraction onward.", "Some citations point out the retraction, and there are more retracted papers now. OpenCitations, a stricter count, finds about two-thirds as many.", BOTH, "still", go={"v": "still"})
ratio = [cited[YRS.index(y)] / max(1, sum(1 for r in live if r["r"].year < y)) for y in YRS[:-1]]
def cityrow(r): return [r["i"], recent(r)]
for r in zombies[:40]:
    n = recent(r)
    if n < 40: continue
    ys = [r["w"]["y"].get(str(y), 0) for y in range(max(2012, r["r"].year - 3), LAST + 1)]; y0 = max(2012, r["r"].year - 3); D.add(f"z:{r['doi'] or r['Record ID']}", "odd", FI.v[r["F"]][0], f"Retracted in {r['r'].year}, still cited {n} times in {LAST}", f"“{clean(r['Title'])[:110]}” {J.v[r['J']][0]}. {r['after']:,} citations since. Reason given: {(next((q for q in r['why'] if not re.search('Investigation|Date of|Notice|Upgrade', q)), 'not stated')).lower()}.", {"k": "line", "x0": y0, "u": "citations a year", "s": [{"n": "Citations", "v": ys, "hi": 1}]}, .45 + min(.45, r["after"] / 3000 + n / 700), "", "Some citations are about the retraction itself, especially for famous cases.", BOTH, "zombie", go={"row": r["i"]})
D.tested("retracted papers followed for citations", len(live))
def outliers(key, table, tot, what, floor, minpapers, score, note, peer=None):
    v = [(i, x, x[-1], x[tot]) for i, x in enumerate(table.v) if x[tot] >= minpapers]; D.tested(what, len(v)); allr = sum(a[2] for a in v) / sum(a[3] for a in v)
    return sorted(((rate(n, t), i, x, n, t) for i, x, n, t in v if n >= floor), key=lambda a: -a[0]), allr * 1e4
fr, fa = outliers("F", FI, 1, "fields", 30, 20000, 0, ""); top = fr[0]
D.add("fields", "gap", "Every field", f"{top[2][0]} has the highest retraction rate of any field", f"{top[0]:.0f} of every 10,000 papers were pulled. {fr[-1][2][0]} has the lowest, at {fr[-1][0]:.1f}.", {"k": "bars", "rows": [[x[2][0].split(",")[0], round(x[0], 1), int(i == 0)] for i, x in enumerate(fr[:10])], "u": "per 10,000"}, .8, W10, FLAG, BOTH, "field", go={"v": "rank", "t": "F"})
for x in fr:
    a = [sum(1 for r in P if r["F"] == x[1] and r["y"] == y and not r["ok"]) / max(1, T["primary_topic.field.id"][str(y)].get(x[2][0], 0)) * 1e4 for y in range(2008, LAST - 1)]; e, l = np.mean(a[2:6]), np.mean(a[-5:-1])
    if l > 4 * e and l > 6: D.add(f"field:{slug(x[2][0])}", "worse", x[2][0], f"Retractions in {x[2][0].lower()} are {l / max(e, .01):.0f} times as common as a decade earlier", f"{l:.0f} of every 10,000 papers, up from {e:.1f}.", {"k": "line", "x0": 2008, "u": "per 10,000 papers", "s": [{"n": "Retracted", "v": [sig(q, 3) for q in a], "hi": 1}]}, .5 + min(.3, math.log10(l / max(e, .1)) / 4), "By the year the paper came out. Recent years will keep rising, since retractions take time.", FLAG, BOTH, "field", go={"e": ["F", x[1]]})
cr, ca = outliers("L", LA, 2, "countries", 30, 5000, 0, ""); ci = {x[2][0]: (k, x) for k, x in enumerate(cr)}; hi = cr[0]
D.add("countries", "gap", "Every country", f"{hi[2][1]} has the highest retraction rate of any country", f"{hi[0]:.0f} of every 10,000 papers. The world figure is about {ca:.0f}.", {"k": "bars", "rows": [[x[2][1], round(x[0], 1), int(i == 0)] for i, x in enumerate(cr[:10])], "u": "per 10,000"}, .78, W10 + " Countries with 5,000 papers or more.", FLAG, BOTH, "country", go={"v": "rank", "t": "L"})
if "CA" in ci:
    k, x = ci["CA"]; can = [r for r in P if LA.ix["CA"] in r["L"] and not r["ok"]]; ab = [r for r in can if len(r["L"]) > 1]; w = C(l for r in ab for l in r["L"] if LA.v[l][0] != "CA").most_common(8)
    D.add("canada", "better", "Canada", f"Canada's retraction rate is about {x[0] / ca:.0%} of the world's", f"{x[0]:.1f} of every 10,000, against about {ca:.0f} worldwide. {x[3]} papers in ten years.", {"k": "bars", "rows": [[NAME[c], round(ci[c][1][0], 1), int(c == "CA")] for c in ("CN", "IN", "JP", "US", "GB", "AU", "DE", "CA") if c in ci], "u": "per 10,000"}, .7, W10, FLAG, BOTH, "country", go={"e": ["L", LA.ix["CA"]]})
    D.add("canada:with", "gap", "Canada", f"{len(ab) / len(can) * 100:.0f}% of Canada's retracted papers had partners in another country", f"Most often {LA.v[w[0][0]][1]} and {LA.v[w[1][0]][1]}.", {"k": "bars", "rows": [[LA.v[l][1], n, int(i == 0)] for i, (l, n) in enumerate(w)], "u": "papers"}, .6, f"All {len(can):,} retracted papers with a Canadian author.", "Canadian research has many foreign partners in general.", RWS, "country", go={"e": ["L", LA.ix["CA"]]})
    zc = sorted(can, key=lambda r: -(recent(r) if r["w"] else 0))[:8]; D.add("canada:still", "worse", "Canada", f"Retracted Canadian papers were cited {sum(recent(r) for r in can if r['w']):,} times in {LAST}", f"The most cited was pulled in {zc[0]['r'].year}.", {"k": "bars", "rows": [[clean(r["Title"])[:34], recent(r), int(i == 0)] for i, r in enumerate(zc)], "u": "citations"}, .66, "", "Some citations point out that the paper was retracted.", BOTH, "still", go={"row": zc[0]["i"]})
    slow = [r["lag"] / 365.25 for r in can if r["lag"] > 0]; allslow = [r["lag"] / 365.25 for r in P if r["lag"] > 0 and not r["ok"]]
    D.add("canada:lag", "odd", "Canada", f"Half of Canada's retracted papers stood for more than {med(slow):.1f} years", f"The world's middle figure is {med(allslow):.1f} years.", {"k": "bars", "rows": [["Canada", sig(med(slow), 2), 1], ["World", sig(med(allslow), 2)]], "u": "years"}, .52, "From publication to retraction.", "Mass clean-ups abroad are quick, which pulls the world figure down.", RWS, "country", go={"e": ["L", LA.ix["CA"]]})
def poisson(n, m):
    if n <= m: return 1.0
    t = math.exp(-m + n * math.log(m) - math.lgamma(n + 1)); s, i = t, n
    while t > s * 1e-12 and i < n + 5000: i += 1; t *= m / i; s += t
    return min(1.0, s)
perland = {}
for x in IN.v: perland.setdefault(x[1], [0, 0]); perland[x[1]][0] += x[-1]; perland[x[1]][1] += x[2]
lands = {c: a / b * 1e4 for c, (a, b) in perland.items() if b > 20000}; tests = sum(1 for x in IN.v if x[2] >= 2000 and x[1] in lands); D.tested("institutions against their own country", tests); best = {}
for i, x in enumerate(IN.v):
    if x[2] < 2000 or not x[1] or x[1] not in lands or x[-1] < 12: continue
    m = x[2] * lands[x[1]] / 1e4; q = x[-1] / m
    if q > 3 and poisson(x[-1], m) * tests < 1e-4: best.setdefault(x[1], []).append((q * math.log(x[-1]) * (4 if x[1] == "CA" else 1), q, i, x))
for c, l in best.items():
    for _, q, i, x in sorted(l, key=lambda a: -a[0])[:4 if c in ("CA", "US", "CN", "IN") else 2]:
        pr = sorted(((rate(y[-1], y[2]), y[0]) for y in IN.v if y[1] == c and y[2] >= 2000), reverse=True)
        D.add(f"inst:{slug(x[0])}", "odd", NAME.get(c, c), f"{x[0]} has {q:.0f} times {NAME.get(c, c)}'s usual retraction rate", f"{x[-1]} of its {x[2]:,} papers from the past decade.", {"k": "bars", "rows": [[n[:30], round(v, 1), int(n == x[0])] for v, n in pr[:7]], "u": "per 10,000"}, .36 + min(.42, math.log(q) / 11 + math.log10(x[-1]) / 16) + (.1 if c == "CA" else 0), f"Compared with every {NAME.get(c, c)} institution. One of {tests:,} checks, and it survives counting them all.", "One research group can drive this. " + FLAG, OA + " and " + RWS, "inst", go={"e": ["I", i]})
mr, ma = outliers("M", FU, 2, "funders", 25, 3000, 0, "")
D.add("funders", "gap", "Funders", f"Papers funded by {mr[0][2][0]} are retracted {mr[0][0] / ma:.0f} times as often as usual", f"{mr[0][3]} of {mr[0][4]:,}. The usual funder has about {ma:.0f} in 10,000.", {"k": "bars", "rows": [[x[2][0][:32], round(x[0]), int(i == 0)] for i, x in enumerate(mr[:9])], "u": "per 10,000"}, .74, W10 + " Funders of 3,000 papers or more.", "Only papers that name their funder are counted. " + FLAG, BOTH, "fund", go={"v": "rank", "t": "M"})
mc = C(m for r in P if not r["ok"] for m in set(r["M"])); lead = mc.most_common(9)
D.add("funders:most", "gap", "Funders", f"{FU.v[lead[0][0]][0]} paid for {lead[0][1]:,} retracted papers, more than any other funder", f"{FU.v[lead[1][0]][0]} is next with {lead[1][1]:,}.", {"k": "bars", "rows": [[FU.v[m][0][:32], n, int(i == 0)] for i, (m, n) in enumerate(lead)], "u": "papers"}, .68, "All years.", "Big funders have more retractions because they fund more papers. " + "Only papers that name their funder are counted.", BOTH, "fund", go={"e": ["M", lead[0][0]]})
cf = [(m, n) for m, n in mc.most_common() if FU.v[m][1] == "CA"][:7]
if len(cf) > 2: D.add("funders:ca", "gap", "Canada", f"Canada's main health funder backed {cf[0][1]} papers that were later retracted" if "Health" in FU.v[cf[0][0]][0] else f"{FU.v[cf[0][0]][0]} backed {cf[0][1]} papers that were later retracted", f"That is {rate(FU.v[cf[0][0]][-1], FU.v[cf[0][0]][2]):.1f} of every 10,000 papers it funded in the past decade.", {"k": "bars", "rows": [[FU.v[m][0][:34], n, int(i == 0)] for i, (m, n) in enumerate(cf)], "u": "papers"}, .64, "All years, papers that name the funder.", "A paper can have several funders. " + FLAG, BOTH, "fund", go={"e": ["M", cf[0][0]]})
burst = C(r["J"] for r in fresh if not r["ok"]); lastyr = C(r["J"] for r in P if 120 < (TODAY - r["r"]).days <= 485 and not r["ok"]); D.tested("journals checked for a sudden wave", len(burst))
for j, n in burst.most_common(12):
    if n < 12 or n < 1.5 * lastyr[j] / 3: continue
    mo = [0] * 24
    for r in P:
        k = (TODAY.year - r["r"].year) * 12 + TODAY.month - r["r"].month
        if r["J"] == j and 0 <= k < 24: mo[23 - k] += 1
    l = [r for r in fresh if r["J"] == j]; why_ = C(x for r in l for x in r["why"] if not re.search("Investigation|Date of|Notice", x)).most_common(1); D.add(f"burst:{slug(J.v[j][0])}", "worse", "This season", f"{J.v[j][0]} pulled {n} papers in four months", f"It pulled {lastyr[j]} in the year before that." + (f" Main reason given: {why_[0][0].lower()}." if why_ else ""), {"k": "line", "x0": TODAY.year - 2 + TODAY.month / 12, "step": 1 / 12, "u": "a month", "s": [{"n": "Retractions", "v": mo, "hi": 1}]}, .6 + min(.35, math.log10(n / (1 + lastyr[j] / 3)) / 4 + n / 900), "", "A clean-up can be a good sign: the journal is acting.", RWS, "burst", go={"e": ["J", j]})
lagp = {}
for r in P:
    if r["r"].year >= LAST - 4 and r["lag"] > 0 and not r["ok"]: lagp.setdefault(r["pub"], []).append(r["lag"] / 365.25)
lagp = sorted(((med(v), k, len(v)) for k, v in lagp.items() if len(v) >= 150), reverse=True); D.tested("publishers", len(lagp))
D.add("slow", "gap", "Publishers", f"{lagp[0][1]} takes the longest to pull papers: {lagp[0][0]:.1f} years", f"{lagp[-1][1]} is fastest, at {lagp[-1][0]:.1f} years.", {"k": "bars", "rows": [[k[:26], sig(v, 2), int(i == 0)] for i, (v, k, n) in enumerate(lagp[:10])], "u": "years"}, .7, f"Middle time from publication to retraction, for papers pulled since {LAST - 4}. Publishers with 150 or more.", "A publisher clearing out old papers will look slow because it is finally acting.", RWS, "pub", go={"v": "time"})
mute = {}
for r in P:
    if r["r"].year >= LAST - 5: a = mute.setdefault(r["pub"], [0, 0]); a[1] += 1; a[0] += any("Limited or No Information" in x for x in r["why"])
mute = sorted(((a / b * 100, k, b) for k, (a, b) in mute.items() if b >= 100), reverse=True)
D.add("mute", "gap", "Publishers", f"{mute[0][1]} gives little or no reason for {mute[0][0]:.0f}% of its retractions", f"Across all publishers it is {sum(any('Limited or No' in x for x in r['why']) for r in P if r['r'].year >= LAST - 5) / sum(r['r'].year >= LAST - 5 for r in P) * 100:.0f}%.", {"k": "bars", "rows": [[k[:26], round(v), int(i == 0)] for i, (v, k, n) in enumerate(mute[:9])], "u": "%"}, .69, f"Since {LAST - 5}, publishers with 100 or more retractions.", "Judged by Retraction Watch staff from the public notice.", RWS, "pub", go={"v": "time"})
kinds = [[sum(1 for r in P if r["r"].year == y and r["g"] == g) for y in range(2008, LAST + 1)] for g in range(2)]; tot = [max(1, yr[y]) for y in range(2008, LAST + 1)]
D.add("fake", "worse", "Every field", f"{kinds[0][-1] / tot[-1] * 100:.0f}% of papers pulled in {LAST} came from paper mills or rigged reviews", f"It was {kinds[0][2] / tot[2] * 100:.0f}% in 2010.", {"k": "line", "x0": 2008, "u": "% of retractions", "s": [{"n": "Fake or rigged", "v": [round(a / b * 100, 1) for a, b in zip(kinds[0], tot)], "hi": 1}, {"n": "Misconduct", "v": [round(a / b * 100, 1) for a, b in zip(kinds[1], tot)]}]}, .82, "Sorted by the reasons Retraction Watch logged.", "Publishers only began naming paper mills in recent years.", RWS, "kind", go={"g": 0})
D.add("eoc", "worse", "Publishers", f"{len(stale):,} papers were flagged as suspect five or more years ago and never resolved", "They still carry an expression of concern, with no retraction logged.", {"k": "bars", "rows": [[k, n, int(i == 0)] for i, (k, n) in enumerate(C(({"Springer": "Springer Nature"}.get(clean(o["Publisher"]).split(" - ")[0].split(" (")[0], clean(o["Publisher"]).split(" - ")[0].split(" (")[0]))[:28] for o in stale).most_common(8))], "u": "papers"}, .84, f"{len(EOC):,} expressions of concern have no matching retraction.", "Some may have been cleared without the database noting it.", RWS, "eoc")
D.add("early", "odd", "Early warning", f"{len(now)} journals now match a pattern that came before mass retractions", f"They doubled in size within two years and already had two retractions. In the past, {fh} of {fn} like that were later hit. For all journals it was {ah} of {an:,}.", {"k": "bars", "rows": [["Matched the pattern", sig(fh / fn * 100, 2), 1], ["Every journal", sig(ah / an * 100, 2)]], "u": "%"}, .9, f"Tested on {test[0][0]} to {test[-1][0]}, using only what was known then. A hit is 20 or more later retractions and over 1% of papers.", f"Most journals that matched were never hit: {fn - fh} of {fn}. This says where to look, not who did wrong.", BOTH, "early", go={"v": "watch"}); D.tested("journals scanned", an)
for k, q in enumerate(groups[:14]):
    D.add(f"group:{slug(IN.v[q['at']][0]) if q['at'] >= 0 else 'none'}:{q['y'][0]}", "odd", LA.v[q["L"][0]][1] if q["L"] else "", f"One circle of {q['people']} authors shares {len(q['rows'])} retracted papers", f"Mostly {FI.v[q['F']][0].lower()}, {q['y'][0]} to {q['y'][1]}" + (f", often from {IN.v[q['at']][0]}." if q["at"] >= 0 else "."), {"k": "line", "x0": q["y"][0], "u": "papers a year", "s": [{"n": "Retracted papers", "v": [sum(P[i]["y"] == y for i in q["rows"]) for y in range(q["y"][0], q["y"][1] + 1)], "hi": 1}]} if q["y"][1] - q["y"][0] > 2 else {"k": "bars", "rows": [[str(y), sum(P[i]["y"] == y for i in q["rows"]), 1] for y in range(q["y"][0], q["y"][1] + 1)], "u": "papers"}, .4 + min(.35, len(q["rows"]) / 400), "Authors linked when they share five or more retracted papers.", "Co-authors are often innocent. In past cases, one person was usually responsible.", BOTH, "group", go={"group": k})
D.tested("pairs of authors", len(ap)); D.tested("pairs of institutions", len(G))
lp = C(p for r in P if not r["ok"] for p in itertools.combinations(sorted(set(r["L"])), 2)); q = lp.most_common(9); D.add("pairs", "link", "Connections", f"{LA.v[q[0][0][0]][1]} and {LA.v[q[0][0][1]][1]} share the most retracted papers", f"{q[0][1]:,} papers had authors in both.", {"k": "bars", "rows": [[f"{LA.v[a][1]} and {LA.v[b][1]}", n, int(i == 0)] for i, ((a, b), n) in enumerate(q)], "u": "papers"}, .62, "", "Countries that publish a lot together will also share more retractions.", RWS, "pairs", go={"v": "net"})
far = sorted(((n, a, b) for a, b, n in E if a in at and b in at and INST[a]["country_code"] and INST[b]["country_code"] and INST[a]["country_code"] != INST[b]["country_code"]), reverse=True)[:8]
if far: D.add("ties", "link", "Connections", f"{INST[far[0][1]]['display_name']} and {INST[far[0][2]]['display_name']} share {far[0][0]} retracted papers", f"One is in {NAME[INST[far[0][1]]['country_code']]}, the other in {NAME[INST[far[0][2]]['country_code']]}. It is the strongest tie between two countries.", {"k": "bars", "rows": [[f"{INST[a]['display_name'][:20]} + {INST[b]['display_name'][:18]}", n, int(i == 0)] for i, (n, a, b) in enumerate(far)], "u": "papers"}, .72, "", "Papers can list a university because one author holds a second post there.", BOTH, "ties", go={"e": ["I", IN.ix[far[0][1]]], "v": "net"})
D.stamp(old("erratum")); f = D.ranked(limit=110); dump(DESK / "erratum.json", D.file(f)); print(len(f), "findings", D.counts); [print(x["s"], x["k"], x["h"], "|", x["t"][:120]) for x in f[:60]]
print("bytes", {p.name: p.stat().st_size for p in OUT.glob("*.*")}, sum(p.stat().st_size for p in (OUT / "p").glob("*")))
