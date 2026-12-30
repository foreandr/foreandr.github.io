"""The news desk every app on this site shares. Each app has a small script that hunts through its own
data and hands findings to this file, which ranks them, stops one topic taking over, remembers when each
was first seen, and writes them in one format. /desk/desk.js draws them the same way everywhere.
There is no AI in any of it: every sentence is a template filled in from a calculation.

A finding: id, kind, place, h (headline), t (what the numbers are), c (chart), w (what could be wrong with
it), how (the test it passed), src, and s, a score from 0 to 1 for how unusual it is.
kind: better, worse, odd (out of line with its peers), link (two things move together), record, gap, trend, junk.
"""
import json, math, time, urllib.request
import numpy as np
KINDS = {"better", "worse", "odd", "link", "record", "gap", "trend", "junk"}

def num(v, u=""):
    if v is None: return "no figure"
    a = abs(v); neg = "-" if v < 0 else ""
    if a and round(a, 1) == 0 and u == "%": return f"{neg}{a:.2f}%" if round(a, 2) else "0%"
    if u == "%": return f"{neg}{a:.0f}%" if a >= 20 or a == round(a) else f"{neg}{a:.1f}%" if a >= 1 else f"{neg}{a:.2g}%"
    if u == "$":
        for n, w in ((1e12, " trillion"), (1e9, " billion"), (1e6, " million")):
            if a >= n: return f"{neg}${a / n:.3g}{w}"
        return f"{neg}${a:,.0f}" if a >= 100 else f"{neg}${a:.2f}"
    for n, w in ((1e9, " billion"), (1e6, " million")):
        if a >= n: return f"{neg}{a / n:.3g}{w}"
    t = f"{a:,.0f}" if a >= 100 or a == round(a) else f"{a:.1f}" if a >= 10 else f"{a:.2g}" if a < 1 else f"{a:.1f}"
    return neg + t + (f" {u}" if u else "")
def slug(t, n=48):
    """A lasting id from a name: list positions move when data is rebuilt, names do not."""
    import re, unicodedata; return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()).strip("-")[:n] or "x" + format(__import__("zlib").crc32(str(t).encode()), "x")
def ordinal(n): return f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def sig(v, n=4): return None if v is None or not math.isfinite(v) else (int(x) if (x := float(f"{v:.{n}g}")) == int(x) and abs(x) < 1e15 else x)
def med(a): return float(np.median(np.asarray(a, float)))
def oddness(a):
    """How far each value sits from the middle, in robust standard deviations: one wild value cannot hide another."""
    a = np.asarray(a, float); m = np.nanmedian(a); d = np.nanmedian(np.abs(a - m)) * 1.4826
    if not d: d = np.nanstd(a) or 1
    return (a - m) / d
def ranks(a):
    a = np.asarray(a, float); o = np.argsort(a, kind="stable"); r = np.empty(len(a)); r[o] = np.arange(len(a)); u, inv, c = np.unique(a, return_inverse=True, return_counts=True); s = np.zeros(len(u)); np.add.at(s, inv, r); return (s / c)[inv]
def corr(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float); a = a - a.mean(); b = b - b.mean(); d = math.sqrt((a @ a) * (b @ b)); return float(a @ b / d) if d else 0.0
def rho(a, b): return corr(ranks(a), ranks(b))
def without(a, b, *z):
    """Rank correlation of a and b after taking out whatever z explains of each."""
    Z = np.column_stack([np.ones(len(a))] + [ranks(x) for x in z]); r = lambda v: (lambda k: k - Z @ np.linalg.lstsq(Z, k, rcond=None)[0])(ranks(v)); return corr(r(a), r(b))
def smooth(s, chance): return 1 / (1 + math.exp(-(s - chance)))

class Desk:
    def __init__(self, app): self.app, self.all, self.counts = app, {}, {}
    def add(self, id, kind, place, h, t, c, score, how="", w="", src="", topic="", **more):
        assert kind in KINDS, kind
        if id in self.all and self.all[id]["s"] >= score: return
        self.all[id] = {"id": id, "k": kind, "p": place, "h": h, "t": t, "c": c, "s": round(max(0, min(1, score)), 3), "how": how, "w": w, "src": src, "topic": topic or id.split(":")[0], **more}
    def tested(self, what, n): self.counts[what] = self.counts.get(what, 0) + int(n)
    def ranked(self, items=None, limit=200):
        """Best first, but each repeat of a topic, kind or place counts for less, so the list stays varied."""
        left = sorted(items if items is not None else self.all.values(), key=lambda f: -f["s"]); seen = {}; out = []
        while left and len(out) < limit:
            best = max(left[:400], key=lambda f: f["s"] * .55 ** seen.get(("t", f["topic"]), 0) * .82 ** seen.get(("p", f["p"]), 0) * .9 ** seen.get(("k", f["k"]), 0)); left.remove(best); out.append(best)
            for k in (("t", best["topic"]), ("p", best["p"])): seen[k] = seen.get(k, 0) + 1
            seen[("k", best["k"])] = (seen.get(("k", best["k"]), 0) + 1) % 7
        return out
    def stamp(self, old):
        """Keep the day each finding was first made, so the page can mark the new ones."""
        today = time.strftime("%Y-%m-%d"); before = {f["id"]: f.get("since", today) for f in (old or {}).get("f", [])}
        for f in self.all.values(): f["since"] = before.get(f["id"], today)
        return today
    def file(self, items, **more): return {"app": self.app, "made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "tested": self.counts, "f": [{k: v for k, v in f.items() if v not in ("", None) and k != "topic"} for f in items], **more}
def fetch(url, t=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 foreandr.github.io"}), timeout=t) as r: return r.read()
def old(app, name=None):
    try: return json.loads(fetch(f"https://raw.githubusercontent.com/foreandr/foreandr.github.io/desk-data/{name or app}.json"))
    except Exception: return None
def dump(path, o): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
