"""What came in this hour, today and this week, what is stored and when each job last ran, for the box on the home page.
Everything is counted from the published data itself. Run hourly: python collector/status.py OUT      OUT/status.json holds the last run and is updated.

New records are kept by the hour they came in, for eight days, so the page can add up any window. A dataset is only downloaded when it changed."""
import calendar, datetime as dt, json, lzma, os, sys, time, urllib.request
from pathlib import Path
REPO = "foreandr/foreandr.github.io"; RAW = f"https://raw.githubusercontent.com/{REPO}/"; OUT = Path(sys.argv[1]) / "status.json"; NOW = int(time.time()); WEEK = NOW - 8 * 86400
def get(url):
    h = {"User-Agent": "foreandr.github.io"}
    if "api.github.com" in url and os.environ.get("GH_TOKEN"): h["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120) as r: return r.read()
        except Exception:
            if i == 2: raise
            time.sleep(4)
api = lambda p: json.loads(get(f"https://api.github.com/repos/{REPO}/{p}")); raw = lambda b, p: get(f"{RAW}{b}/{p}?{NOW // 60}")
stamp = lambda s: calendar.timegm(time.strptime(s[:16], "%Y-%m-%dT%H:%M"))
old = json.loads(OUT.read_text()) if OUT.exists() else {}; hours = {k: {int(h): n for h, n in v.items() if int(h) >= WEEK} for k, v in old.get("hours", {}).items()}; mark = old.get("mark", {}); warn = []
def add(k, t, n):
    if t >= WEEK and n: h = t // 3600 * 3600; hours.setdefault(k, {}); hours[k][h] = hours[k].get(h, 0) + n

# ---- size and age of every store
STORE = {"provenance": ["press-data"], "groundswell": ["youtube-data"], "sentience": ["sky-data", "city-data", "world-data", "country-data"], "erratum": ["science-data"], "money-flows": ["money-flows-data"], "desk": ["desk-data", "x-posts"]}
size, tip, files = {}, {}, {}
for app, branches in STORE.items():
    size[app] = 0
    for b in branches:
        try: c = api(f"commits/{b}"); tip[b] = [c["sha"], stamp(c["commit"]["committer"]["date"])]; files[b] = {f["path"]: f["size"] for f in api(f"git/trees/{b}?recursive=1")["tree"] if f["type"] == "blob"}; size[app] += sum(files[b].values())
        except Exception as e: warn.append(f"{b}: {e!r}"[:120])
main = {f["path"]: f["size"] for f in api("git/trees/main?recursive=1")["tree"] if f["type"] == "blob"}
size["colloquy"] = sum(s for p, s in main.items() if p.startswith("graph/data/")); size["sentience"] += sum(s for p, s in main.items() if p.startswith("sentience/data/"))
changed = lambda b: b in tip and mark.get(b) != tip[b][0]
def attempt(f):
    try: f()
    except Exception as e: warn.append(f"{f.__name__}: {e!r}"[:160]); print("::warning::", warn[-1], flush=True)

# ---- what came in
def press():
    if not changed("press-data"): return
    upto = mark.get("press-upto", WEEK); top = upto
    for p in sorted(files["press-data"]):
        if not p.startswith("archive/articles/") or int(p.split("/")[-1].split(".")[0]) <= upto: continue
        for l in lzma.decompress(raw("press-data", p)).decode().splitlines():
            s = json.loads(l).get("s") or 0
            if s > upto: add("provenance", s, 1); top = max(top, s)
    mark["press-upto"] = top; mark["press-data"] = tip["press-data"][0]
def youtube():
    if not changed("youtube-data"): return
    s = json.loads(lzma.decompress(raw("youtube-data", "state.json.xz"))); hours["groundswell"] = {}
    for p in s["videos"]["fields"]["p"]:
        if p and p <= NOW: add("groundswell", p, 1)
    held["groundswell"] = [len(s["videos"]["ids"]), "videos", len(s["channels"]["ids"]), "channels"]; mark["youtube-data"] = tip["youtube-data"][0]
def sky():
    if not changed("sky-data"): return
    w = json.loads(raw("sky-data", "world.json"))
    if w["end"] > mark.get("sky-upto", 0): add("sentience", w["end"], w["fixes"]); mark["sky-upto"] = w["end"]
    mark["sky-data"] = tip["sky-data"][0]
def city():
    if not changed("city-data"): return
    j = json.loads(raw("city-data", "atlas/index.json")); n = sum(s["c"] for s in j["sets"]); mark["city-n"] = n; mark["city-data"] = tip["city-data"][0]
    if j["made"] != mark.get("city-made"): add("sentience", stamp(j["made"] + "T12:00"), n); mark["city-made"] = j["made"]
def countries():
    if not changed("country-data"): return
    j = json.loads(raw("country-data", "index.json")); mark["fresh-n"] = j["figures"]; mark["country-data"] = tip["country-data"][0]
    if j["made"] != mark.get("fresh-made"): add("sentience", tip["country-data"][1], j["figures"]); mark["fresh-made"] = j["made"]
def graph():
    m = json.loads(raw("main", "graph/data/meta.json"))
    if m["made"] != mark.get("graph-made"): add("colloquy", stamp(m["made"]), m["videos"] + m["fights"]); mark["graph-made"] = m["made"]
    held["colloquy"] = [m["videos"], "videos", m["people"], "people"]; last["colloquy"] = stamp(m["made"])
def science():
    if not changed("science-data"): return
    j = json.loads(raw("science-data", "core.json")); n = j["n"]; add("erratum", stamp(j["made"]), max(0, n - mark["science-n"]) if "science-n" in mark else 0); mark["science-n"] = n; mark["science-data"] = tip["science-data"][0]; held["erratum"] = [n, "retracted papers"]
def flows():
    if not changed("money-flows-data"): return
    j = json.loads(raw("money-flows-data", "core.json")); n = j["links"]; add("money-flows", tip["money-flows-data"][1], n); held["money-flows"] = [j["n"], "names", n, "links"]; mark["money-flows-data"] = tip["money-flows-data"][0]
    k = json.loads(raw("money-flows-data", "desk.json")); mark["flows-stats"] = [sum(v for a, v in k.get("tested", {}).items() if "false alarm" not in a), len(k["f"])]
def stats():
    """Checks run by the statistics, and what they kept, app by app."""
    if not changed("desk-data"): return
    keep = {}
    for a in ("provenance", "sentience", "colloquy", "groundswell", "erratum"):
        j = json.loads(raw("desk-data", a + ".json")); n = sum(v for k, v in j["tested"].items() if "false alarm" not in k); keep[a] = [n, len(j["f"])]
        if j["made"] != mark.get("desk-" + a): add("checks", stamp(j["made"]), n); mark["desk-" + a] = j["made"]
    j = json.loads(raw("desk-data", "leads.json")); keep["dug"] = len(j["leads"])
    if j["made"] != mark.get("desk-leads"): add("checks", stamp(j["made"]), j["tests"]); mark["desk-leads"] = j["made"]
    mark["desk-data"] = tip["desk-data"][0]; old["stats"] = {**keep, "money-flows": mark.get("flows-stats", [0, 0])}
held = old.get("held", {}); last = {}
for f in (press, youtube, sky, city, countries, graph, science, flows, stats): attempt(f)
if files.get("press-data"): held["provenance"] = [json.loads(raw("press-data", "feed.json"))["configuredSources"], "news sites"]
held["sentience"] = [mark.get("city-n", 0) + mark.get("fresh-n", 0), "city and country figures"]
last.update(provenance=tip.get("press-data", [0, 0])[1], groundswell=tip.get("youtube-data", [0, 0])[1], erratum=tip.get("science-data", [0, 0])[1], desk=tip.get("desk-data", [0, 0])[1], **{"money-flows": tip.get("money-flows-data", [0, 0])[1]}, sentience=max([tip[b][1] for b in STORE["sentience"] if b in tip] or [0]))
# ---- jobs run on GitHub in the past week. The news crawl lives in another repository, so it is not counted.
runs = {}
def jobs():
    since = dt.datetime.fromtimestamp(NOW - 7 * 86400, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for page in range(1, 11):
        r = api(f"actions/runs?per_page=100&page={page}&created=%3E{since}")["workflow_runs"]
        for x in r:
            if x["event"] == "dynamic" or x["name"] in ("Status", "Pack Colloquy") or x["conclusion"] == "cancelled": continue
            h = stamp(x["created_at"]) // 3600 * 3600; q = runs.setdefault(h, [0, 0]); q[0] += 1; q[1] += x["conclusion"] == "failure"
        if len(r) < 100: break
attempt(jobs)
posts = old.get("posts", 0)
try: posts = len(json.loads(raw("x-posts", "state.json"))["posts"])
except Exception as e: warn.append(repr(e)[:80])
total = sum(size.values()); grew = [g for g in old.get("grew", []) if g[0] >= WEEK]
if not grew or NOW - grew[-1][0] > 5 * 3600: grew.append([NOW, total])
OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(json.dumps({"at": NOW, "began": old.get("began", NOW), "size": size, "total": total, "last": last, "held": held, "hours": hours, "stats": old.get("stats", {}), "runs": runs, "posts": posts, "grew": grew, "mark": mark}, separators=(",", ":")))
print("stored", f"{total / 1e6:.1f} MB", {k: f"{v / 1e6:.1f}" for k, v in size.items()}); print({k: sum(v.values()) for k, v in hours.items()}, held, old.get("stats"), "runs", sum(v[0] for v in runs.values()), posts, warn)
