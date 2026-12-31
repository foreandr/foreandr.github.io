"""The memory of the morning lead check: which findings are worth opening today, given everything already looked at.
Plain code, no AI. The log lives in a private page; this only reads a copy of it. What people did with our posts on X
comes from the public x-posts branch. Nobody has to rate anything.
Run: python collector/ledger.py LOG OUT.json      LOG is a file saved from the log (missing or empty is fine).

A finding comes back only if it is new, if its "look again" day has come, or if its own numbers moved enough: 25% for a
dead one, 40% for one already sent, 10% for one being watched. Years do not count as numbers.
Order: the finding's own score, times how often its kind has survived checking so far, with a small nudge toward kinds
hardly tried, one specific place in Toronto first, then Toronto and Canada, then science. X moves it up to 15% up or 25%
down, by the same sum the poster uses, once 12 posts are two days old. At most two of a kind and four from one app.
One slot in five ignores all that and is drawn at random, so nothing is shut out for good.
X can change the order. It can never change whether something counts as true."""
import datetime as dt, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from desk import fetch, slug
sys.path.insert(0, str(Path(__file__).parent.parent / "poster")); from post import lift
ROOT = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/desk-data/"; XP = ROOT.replace("desk-data", "x-posts") + "state.json"; TODAY = dt.date.today().isoformat()
def docs(p):
    """Reads what the database tool saved: one document per line, or one object holding them all."""
    out = {}; t = Path(p).read_text() if Path(p).exists() else ""
    def take(o):
        if isinstance(o, list): [take(x) for x in o]
        elif isinstance(o, dict) and "docs" in o: take(o["docs"])
        elif isinstance(o, dict) and "id" in o and isinstance(o.get("data"), dict): out[o["id"]] = {**o["data"], "_version": o.get("version")}
    try: take(json.loads(t))
    except ValueError:
        for l in t.splitlines():
            try: take(json.loads(l))
            except ValueError: pass
    return out
def area(x): return {"buy": "contracts", "yr": "rights", "price": "prices", "fresh": "prices"}.get(x["from"].split(":")[0], x["app"])      # Sentience covers many subjects, so each counts on its own
def key(app, id): return slug(app + "-" + id, 80)
def figures(t):
    """The numbers in a headline, years left out."""
    o = []
    for n, big in re.findall(r"(?<![\w.])(\d[\d,]*\.?\d*)\s*(million|billion|trillion)?", t):
        v = float(n.replace(",", "").rstrip(".") or 0)
        if not big and "," not in n and "." not in n and 1900 <= v <= 2100: continue
        o.append(v * {"million": 1e6, "billion": 1e9, "trillion": 1e12}.get(big, 1))
    return o
def moved(a, b):
    """Biggest change among matching numbers. Different counts of numbers means the sentence itself changed."""
    x, y = figures(a), figures(b)
    return 1.0 if len(x) != len(y) else max((abs(q - p) / max(abs(p), abs(q)) for p, q in zip(x, y) if p != q), default=0.0)
LOCAL = ("hood", "spot", "city", "dash", "cma", "share", "odd", "buy")
def lean(app, id, h):
    """Where he wants to look first: one specific place in Toronto, then Toronto and Canada, then science, then the rest."""
    if app == "police" or app == "sentience" and id.split(":")[0] in ("spot", "hood"): return 1.6      # one place, one offence: the kind he asked for
    if app == "sentience" and id.split(":")[0] in LOCAL or re.search(r"\bToronto|\bOntario|\bCanad", h): return 1.2
    return {"erratum": 1.1, "colloquy": .8, "groundswell": .8}.get(app, 1)
def family(app, id): return app + ":" + id.split(":")[0]
def findings():
    for app in ("sentience", "provenance", "groundswell", "colloquy", "erratum"):
        try: d = json.loads(fetch(ROOT + app + ".json"))
        except Exception as e: print("missed", app, repr(e)[:80]); continue
        age = (dt.date.today() - dt.date.fromisoformat(d["made"][:10])).days
        if age > 2: print("STALE:", app, "was last made", d["made"])
        for f in d["f"]:
            if f["k"] != "junk": yield app, f["id"], f["h"], f["t"] + (" " + f["why"] if f.get("why") else ""), f["s"], f.get("since", ""), f
    try: L = json.loads(fetch(ROOT + "leads.json"))
    except Exception: return
    for l in L["leads"]:
        n = l.get("hood") if l["kind"] == "spot" else l["what"]; yield "police", f"{l['kind']}:{l['crime']}:{slug(n)}", f"{l['crime']} at {l['what']}, {n}: {l['counts'][-1]} in {l['years'][-1]}, {l['counts'][-2]} the year before", f"{l['times']} times what was expected.", min(.95, .55 + l["times"] / 20), "", l
def on_x(posts, log):
    """The latest X numbers for each logged lead that was posted, to copy into the log."""
    own = {key(d.get("app", ""), d["from"]): k for k, d in log.items() if d.get("from")}; own.update({a: k for k, d in log.items() for a in d.get("also") or {}})
    out = {}
    for p in posts:
        k = own.get(key("sentience", p["id"]))
        if k and p.get("seen"): m = p["seen"][-1]; out[k] = {"url": "https://x.com/i/status/" + p["x"], "views": m["views"], "likes": m["likes"], "replies": m["replies"], "reposts": m["reposts"], "deleted": bool(p.get("deleted")), "_version": log[k].get("_version")}
    return out
def plan(items, log, posts=(), slots=12, seed=None):
    rnd = random.Random(seed or TODAY); fam = {}; up = lift(list(posts))
    # one lead can surface as several findings: "also" lists the others, each with its own headline as last seen
    twin = {a: {**d, "seen": t} for d in log.values() for a, t in (d.get("also") or {}).items()}
    def note(f, good): a = fam.setdefault(f, [0.0, 0]); a[0] += good; a[1] += 1
    for k, d in log.items():
        if d.get("status") in ("sent", "killed") and d.get("from"): note(family(d.get("app", ""), d["from"]), 1 if d["status"] == "sent" else 0)
    out, skipped = [], {"dead": 0, "sent": 0, "watching": 0}
    items = list(items); spots = {i for a, i, *_ in items if a == "sentience" and i.startswith("spot:")}
    for app, id, h, t, s, since, raw in items:
        if app == "police" and id.startswith("spot:") and "spot:" + id.split(":")[1] + ":" + id.rsplit("-", 1)[-1] in spots: continue   # same place, already listed
        k = key(app, id); d = log.get(k) or twin.get(k); why = "new"
        if d:
            m = moved(d.get("seen", ""), h + " " + t) if d.get("seen") else 0; st = d.get("status"); due = d.get("after") and d["after"] <= TODAY
            if due: why = "its look-again day has come: " + str(d.get("again", ""))
            elif m >= {"killed": .25, "sent": .4, "watch": .1}.get(st, .25): why = f"its numbers moved {m:.0%} since the last look"
            else: skipped[{"killed": "dead", "sent": "sent"}.get(st, "watching")] += 1; continue
        good, n = fam.get(family(app, id), (0, 0)); pay = (1 + good) / (3 + n)
        out.append({"key": k, "app": app, "from": id, "h": h, "t": t, "score": s, "why_now": why, "since": since, "kind_paid": f"{good:g} of {n}", "rank": round(s * lean(app, id, h) * (.5 + pay) * (1.15 if since >= (dt.date.today() - dt.timedelta(1)).isoformat() and since else 1) * (1 + (up.get(id.split(":")[0], 0) if app == "sentience" else 0)) + (.5 if d else 0), 3), "before": {q: d[q] for q in ("status", "why", "line", "checks", "last", "_version") if q in d} if d else None, "raw": raw})
    here = {key(a, i) for a, i, *_ in items}        # leads that came from elsewhere have no daily finding: only their day brings them back
    for k, d in log.items():
        if k not in here and d.get("after") and d["after"] <= TODAY and d.get("status") != "sent":
            out.append({"key": k, "app": d.get("app", ""), "from": d.get("from", ""), "h": d["h"], "t": d.get("line", ""), "score": .8, "why_now": "its look-again day has come: " + str(d.get("again", "")), "rank": 1.3, "before": {q: d[q] for q in ("status", "why", "line", "checks", "links", "last", "_version") if q in d}, "raw": None})
    out.sort(key=lambda x: -x["rank"]); pick, used, per = [], {}, {}
    for x in out:                                   # no more than two of one kind a day
        f = family(x["app"], x["from"])
        if used.get(f, 0) < 2 and per.get(area(x), 0) < 4 and len(pick) < slots - slots // 5: pick.append(x); used[f] = used.get(f, 0) + 1; per[area(x)] = per.get(area(x), 0) + 1
    rest = [x for x in out if x not in pick and x["score"] >= .3]
    for x in rnd.sample(rest, min(slots // 5, len(rest))): pick.append({**x, "why_now": x["why_now"] + " (random slot)"})
    return pick, skipped, fam, len(out)
if __name__ == "__main__":
    log = docs(sys.argv[1])
    try: posts = json.loads(fetch(XP))["posts"]
    except Exception as e: posts = []; print("no X numbers:", repr(e)[:80])
    pick, skipped, fam, n = plan(findings(), log, posts)
    Path(sys.argv[2]).write_text(json.dumps({"today": TODAY, "candidates": pick, "skipped": skipped, "on_x": on_x(posts, log), "x_lift": lift(posts), "kinds": {k: f"{a:g} good of {b}" for k, (a, b) in fam.items()}}, ensure_ascii=False, indent=1))
    print(len(log), "in the log,", len(posts), "posts on X. Skipped", skipped, "|", n, "open,", len(pick), "to consider"); [print(f"{x['rank']:.2f} {x['key']} | {x['h'][:90]} | {x['why_now']}") for x in pick]
