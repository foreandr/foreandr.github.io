"""Downloads what Erratum is built from. No keys, no accounts.
 1. Retraction Watch database (Crossref, free): every retraction, with date and reasons.
 2. OpenAlex (CC0): for each retracted paper, its field, institutions, countries, funders and citations by year.
 3. OpenAlex bulk files: every journal, institution and funder, with papers per year, so counts can become rates.
Run: python collector/science_get.py RAW_FOLDER"""
import collections, concurrent.futures as cf, csv, gzip, hashlib, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
RAW = Path(sys.argv[1]); RAW.mkdir(parents=True, exist_ok=True)
S3 = "https://openalex.s3.amazonaws.com/"; API = "https://api.openalex.org/works?"
def fetch(u, t=180):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "foreandr.github.io", "Accept-Encoding": "gzip"}), timeout=t) as r: b = r.read(); return gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
        except Exception as e:
            if i == 4: raise
            time.sleep(4 * i + 3)
def api(**q): return json.loads(fetch(API + urllib.parse.urlencode(q, safe=":,|-.")))
short = lambda u: (u or "").rsplit("/", 1)[-1]

def watch():
    b = fetch("https://gitlab.com/crossref/retraction-watch-data/-/raw/main/retraction_watch.csv", 600); assert len(b) > 5e7; (RAW / "rw.csv").write_bytes(b)
def works():
    """Retracted papers, a slice of dates at a time (a list can only be paged to 10,000)."""
    Y = time.gmtime().tm_year; cuts = [("1800-01-01", "2001-12-31")] + [(f"{y}-01-01", f"{y}-12-31") for y in range(2002, 2018)] + [(f"{y}-{a}", f"{y}-{b}") for y in range(2018, Y + 1) for a, b in (("01-01", "01-31"), ("02-01", "04-30"), ("05-01", "07-31"), ("08-01", "10-31"), ("11-01", "12-31"))]
    sel = "id,doi,publication_date,cited_by_count,counts_by_year,primary_location,authorships,primary_topic,funders"
    def page(a):
        (lo, hi), p = a; d = api(filter=f"is_retracted:true,from_publication_date:{lo},to_publication_date:{hi}", select=sel, sort="publication_date,id" if False else "publication_date", page=p, **{"per-page": 200}); return d["meta"]["count"], [slim(w) for w in d["results"]]
    out = {}
    with cf.ThreadPoolExecutor(5) as x:
        first = list(x.map(page, [(c, 1) for c in cuts])); rest = [(c, p) for c, (n, _) in zip(cuts, first) for p in range(2, min(50, -(-n // 200)) + 1)]
        for _, l in first + list(x.map(page, rest)):
            for w in l: out[w["id"]] = w
    print("retracted papers", len(out), "of", sum(n for n, _ in first)); assert len(out) > 80000; f = gzip.open(RAW / "works.json.gz", "wt"); json.dump(list(out.values()), f, separators=(",", ":")); f.close()
def slim(w):
    src = ((w.get("primary_location") or {}).get("source") or {}); t = w.get("primary_topic") or {}
    inst, lands = [], []
    for a in w["authorships"]:
        for i in a["institutions"]:
            if i["id"] and short(i["id"]) not in inst: inst.append(short(i["id"]))
        for c in a["countries"]:
            if c not in lands: lands.append(c)
    # Authors are kept only as scrambled numbers: enough to count who shares papers, not to name anyone.
    who = [int(hashlib.blake2b(short(a["author"]["id"]).encode(), digest_size=6).hexdigest(), 16) for a in w["authorships"] if a["author"].get("id")]
    return {"id": short(w["id"]), "doi": (w["doi"] or "").replace("https://doi.org/", "").lower(), "d": w["publication_date"], "c": w["cited_by_count"], "y": {y["year"]: y["cited_by_count"] for y in w["counts_by_year"]}, "j": short(src.get("id")), "i": inst, "l": lands, "a": who, "f": (t.get("field") or {}).get("display_name"), "s": (t.get("subfield") or {}).get("display_name"), "t": t.get("display_name"), "m": [short(f["id"]) for f in w.get("funders") or []]}
def bulk():
    def ls(p):
        out, t = [], ""
        while True:
            x = fetch(f"{S3}?list-type=2&prefix={p}" + (f"&continuation-token={urllib.parse.quote(t, safe='')}" if t else "")).decode(); out += re.findall(r"<Key>([^<]*\.gz)</Key>", x); m = re.search("<NextContinuationToken>(.*?)<", x)
            if not m: return out
            t = m[1]
    for kind, keep in (("sources", ("issn_l", "display_name", "host_organization_name", "country_code", "type", "is_in_doaj", "works_count", "is_core", "apc_usd")), ("institutions", ("display_name", "country_code", "type", "works_count", "lineage", "is_super_system")), ("funders", ("display_name", "country_code", "works_count"))):
        rows = {}
        with cf.ThreadPoolExecutor(8) as x:
            for b in x.map(lambda k: fetch(S3 + urllib.parse.quote(k)), ls(f"data/jsonl/{kind}/")):
                for l in gzip.decompress(b).splitlines():
                    o = json.loads(l)
                    if (o.get("works_count") or 0) < (20 if kind != "sources" else 5): continue
                    r = {k: o.get(k) for k in keep}; r["y"] = {c["year"]: [c["works_count"], c["cited_by_count"]] for c in o.get("counts_by_year") or []}
                    if kind == "sources": r["f"] = collections.Counter(t["field"]["display_name"] for t in o.get("topics") or []).most_common(1)[0][0] if o.get("topics") else None
                    if kind == "institutions": g = o.get("geo") or {}; r.update(city=g.get("city"), region=g.get("region"), at=[g.get("latitude"), g.get("longitude")])
                    rows[short(o["id"])] = r
        with gzip.open(RAW / f"{kind}.json.gz", "wt") as f: json.dump(rows, f, separators=(",", ":"))
        print(kind, len(rows))
def totals():
    """Papers of every kind, per year, by country and by field: the bottom half of every rate."""
    T = {}; types = "type:article|review|conference-paper|book-chapter"
    for y in range(2000, time.gmtime().tm_year + 1):
        for g in ("authorships.countries", "primary_topic.field.id"):
            d = api(filter=f"publication_year:{y},{types}", group_by=g); T.setdefault(g, {})[y] = {(short(r["key"]) if "." in g and g[0] == "a" else r["key_display_name"]): r["count"] for r in d["group_by"]}
    (RAW / "totals.json").write_text(json.dumps(T)); print("totals", {k: len(v) for k, v in T.items()}, list(T["authorships.countries"][2020].items())[:3], list(T["primary_topic.field.id"][2020].items())[:3])
if __name__ == "__main__":
    KEPT = {"works": "works.json.gz", "totals": "totals.json", "watch": "rw.csv"}
    for f in (watch, works, bulk, totals):
        if f.__name__ not in sys.argv[2:] and len(sys.argv) > 2: continue
        t = time.time()
        try: f(); print(f.__name__, round(time.time() - t), "s", flush=True)
        except Exception as e:                      # the free daily allowance can run out: carry on with the last copy
            if not (RAW / KEPT.get(f.__name__, "none")).exists(): raise
            print("::warning::kept the last", KEPT[f.__name__], repr(e)[:120], flush=True)
