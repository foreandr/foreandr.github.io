"""Groundswell's news desk: hunts through a few days of YouTube. Usage: python collector/desk_groundswell.py OUT [trends.json.gz]"""
import collections, gzip, json, math, re, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); from desk import *
OUT = Path(sys.argv[1]); D = Desk("groundswell"); raw = Path(sys.argv[2]).read_bytes() if len(sys.argv) > 2 else fetch("https://raw.githubusercontent.com/foreandr/foreandr.github.io/youtube-data/trends.json.gz")
Y = json.loads(gzip.decompress(raw)); V = Y["videos"]; S = Y["stories"]; NOW = Y["updatedAt"]; SRC = "Groundswell, public YouTube pages"; NOTE = "Covers the channels this site follows, not all of YouTube."
cut = lambda t, n=80: re.sub(r"\s+", " ", t).strip()[:n].rstrip() + ("…" if len(t) > n else ""); go = lambda v: {"video": v["id"]}; names = lambda L: [cut(v["channel"], 26) for v in L]
D.tested("videos compared", len(V)); D.tested("stories compared", len(S))
for w in Y["rising"]:
    r = w["now"] / max(1, w["before"])
    if r < 2.5 or w["word"] in ("united",): continue
    D.add(f"word:{w['word']}", "trend", "Titles", f"“{w['word'].title() if len(w['word']) > 3 else w['word']}” is in {r:.0f} times as many titles as usual", f"{w['now']:,} videos in the last two days, against about {w['before']:,} normally.", {"k": "bars", "rows": [["Now", w["now"], 1], ["Usual", w["before"]]], "u": ""}, .35 + min(.45, math.log(r) / 6 + math.log10(w["now"]) / 14), "Counts titles from every channel followed.", NOTE, SRC, "word", go={"q": w["word"]})
R = [v for v in V if v.get("subs") and v["subs"] >= 1000 and v.get("views") and v["views"] >= 5000]
if len(R) > 50:
    x = np.log10([v["subs"] for v in R]); y = np.log10([v["views"] for v in R]); f = np.polyfit(x, y, 1); z = oddness(y - np.polyval(f, x)); seen = set(); n = 0; pick_ = sorted(np.random.default_rng(1).choice(len(R), min(len(R), 240), replace=False).tolist())
    for i in np.argsort(-(y - x) - z * .3):
        v = R[i]
        if v["channel"] in seen or v["views"] < 20 * v["subs"] or n >= 6: continue
        seen.add(v["channel"]); n += 1; k = pick_ + ([] if i in pick_ else [int(i)]); D.add(f"small:{v['id']}", "odd", cut(v["channel"], 40), f"A channel with {num(v['subs'])} subscribers has a video at {num(v['views'])} views", f"“{cut(v['title'])}” That is {v['views'] / v['subs']:,.0f} views for every subscriber.", {"k": "scatter", "x": "Subscribers", "y": "Views", "xu": "", "yu": "", "log": [1, 1], "ids": "names", "names": names([R[j] for j in k]), "p": [[R[j]["subs"], R[j]["views"]] for j in k], "hi": [k.index(int(i))]}, .45 + min(.4, math.log10(v["views"] / v["subs"]) / 7), f"Compared with {len(R):,} videos. The chart shows a random 240 of them.", "Paid promotion, or a clip of someone famous, can do this too.", SRC, "small", go=go(v))
C = [v for v in V if v.get("comments") and v.get("views", 0) >= 30000 and v["comments"] >= 300]
if len(C) > 40:
    r = np.array([v["comments"] / v["views"] * 1000 for v in C]); z = oddness(np.log(r)); m = med(r); seen = set()
    for i in np.argsort(-z)[:8]:
        v = C[i]
        if z[i] < 2 or v["channel"] in seen: continue
        seen.add(v["channel"]); D.add(f"talk:{v['id']}", "odd", cut(v["channel"], 40), f"People are arguing under this one: {r[i]:.0f} comments for every 1,000 views", f"“{cut(v['title'])}” The usual rate is {m:.1f}.", {"k": "strip", "v": [sig(math.log10(q), 3) for q in r[:1]] and [sig(q, 3) for q in np.minimum(r, np.quantile(r, .995) if r[i] < np.quantile(r, .995) else r[i])][:400], "names": names(C)[:400], "hi": int(i) if i < 400 else None, "u": "per 1,000 views"}, smooth(z[i], 2.8) * .85, f"Compared with {len(C)} videos over 30,000 views.", "Giveaways and live chats raise this too.", SRC, "talk", go=go(v))
T = [t for t in Y["themes"] if t["theme"] != "Other"]; tv, tw = sum(t["videos"] for t in T), sum(t["views"] for t in T); best = sorted(T, key=lambda t: -(t["views"] / tw) / (t["videos"] / tv))
b, w = best[0], next(t for t in best[::-1] if t["videos"] > 300); per = lambda t: t["views"] / t["videos"]
D.add("themes", "gap", "Themes", f"{b['theme']} makes {b['videos'] / tv * 100:.1f}% of the videos and gets {b['views'] / tw * 100:.0f}% of the views", f"Each {b['theme'].lower()} video averages {num(per(b))} views. {w['theme']} sits at the other end with {num(per(w))}.", {"k": "bars", "rows": [[t["theme"], round(per(t)), int(t is b)] for t in sorted(T, key=lambda t: -per(t))[:9]], "u": ""}, .62, "Average views per video by theme.", "Themes are read from titles and channel labels, and a third of videos have none.", SRC, "themes", go={"theme": b["theme"]})
vs = np.sort([v.get("views") or 0 for v in V])[::-1]; k = max(1, len(vs) // 100); s = vs[:k].sum() / vs.sum() * 100
D.add("one", "gap", "Every channel", f"One video in a hundred takes {s:.0f}% of the views", f"Among the {len(V):,} biggest recent videos, {k} of them hold {num(float(vs[:k].sum()))} views between them.", {"k": "pie", "rows": [["The top 1%", sig(float(s), 3), 1], ["The other 99%", sig(float(100 - s), 3)]], "u": "%"}, .5, "", "This list already leaves out the smallest videos, so the real split is steeper.", SRC, "one")
for t in S:
    l = t["timeline"]
    if len(l) < 8 or sum(l) < 40: continue
    late, early = sum(l[-3:]) / 3, sum(l[:-3]) / (len(l) - 3); r = (late + 1) / (early + 1)
    if r > 1.7 or r < .35: D.add(f"story:{t['id']}", "trend", t["theme"], f"{'Picking up' if r > 1 else 'Fading'}: {cut(t['title'], 90)}", f"{t['channels']:,} channels, {t['count']:,} videos and {num(t['views'])} views so far. New videos are coming {'%.1f times as fast' % r if r > 1 else '%.0f%% slower' % ((1 - r) * 100)} as before." if r > 1 else f"{t['channels']:,} channels and {num(t['views'])} views. New videos have slowed by {(1 - r) * 100:.0f}%.", {"k": "line", "x0": 0, "u": "", "s": [{"n": "New videos, oldest to newest", "v": l, "hi": 1}]}, (.35 if r > 1 else .2) + min(.3, math.log10(t["channels"]) / 9) + min(.25, abs(math.log(r)) / 6), "The story's last quarter against the rest of it.", "", SRC, "story" + ("up" if r > 1 else "down"), go={"story": t["id"]})
    if t["channels"] >= 12 and t["views"] / t["count"] > 0:
        pass
A = [(t, t["views"] / t["count"]) for t in S if t["count"] >= 12]
if len(A) > 20:
    x = np.log10([t["count"] for t, _ in A]); y = np.log10([max(1, v) for _, v in A]); z = oddness(y - np.polyval(np.polyfit(x, y, 1), x)); ch = lambda i: {"k": "scatter", "x": "Videos about it", "y": "Views per video", "xu": "", "yu": "", "log": [1, 1], "ids": "names", "names": [cut(t["title"], 24) for t, _ in A], "p": [[t["count"], round(v)] for t, v in A], "hi": [int(i)]}
    for i in np.argsort(-z)[:4]:
        t, v = A[i]
        if z[i] > 1.7: D.add(f"want:{t['id']}", "odd", t["theme"], f"More people want this than are covering it: {cut(t['title'], 80)}", f"Only {t['count']} videos from {t['channels']} channels, averaging {num(v)} views each.", ch(i), smooth(z[i], 2.2) * .85, f"Views per video against how many videos there are, for {len(A)} stories.", "One runaway hit can carry a story.", SRC, "want", go={"story": t["id"]})
    for i in np.argsort(z)[:2]:
        t, v = A[i]
        if z[i] < -1.8: D.add(f"glut:{t['id']}", "odd", t["theme"], f"Everyone is covering it, few are watching: {cut(t['title'], 80)}", f"{t['count']} videos from {t['channels']} channels, averaging {num(v)} views each.", ch(i), smooth(-z[i], 2.6) * .7, f"Views per video against how many videos there are, for {len(A)} stories.", "", SRC, "glut", go={"story": t["id"]})
L = [v for v in V if v.get("seconds", 0) > 60 and v.get("views") and v.get("subs")]
if len(L) > 200:
    a = np.array([v["seconds"] / 60 for v in L]); b = np.array([v["views"] for v in L], float); c = np.array([v["subs"] for v in L], float); r, p = rho(a, b), without(a, b, c); q = [1, 4, 10, 20, 40, 90, 1e9]; lab = ["1 to 4 min", "4 to 10", "10 to 20", "20 to 40", "40 to 90", "Over 90"]; m = [med(b[(a >= q[i]) & (a < q[i + 1])] / c[(a >= q[i]) & (a < q[i + 1])] * 100) if ((a >= q[i]) & (a < q[i + 1])).sum() > 15 else 0 for i in range(6)]; bi = int(np.argmax(m)); D.tested("lengths compared", len(L))
    D.add("length", "link" if abs(p) > .15 else "trend", "Every channel", f"Videos {("running " + lab[bi].lower().replace(" min", "") + " minutes") if bi < 5 else "over 90 minutes"} do best for their channel's size", f"They reach {m[bi]:.0f} views for every 100 subscribers. The worst length reaches {min(x for x in m if x):.0f}.", {"k": "bars", "rows": [[l, sig(x, 3), int(i == bi)] for i, (l, x) in enumerate(zip(lab, m)) if x], "u": ""}, .5, f"Middle video of each length, {len(L):,} videos.", "Only videos that already made this site's list, so the flops are missing.", SRC, "length", checks=[["Differs between lengths", 1], ["Length still matters after allowing for channel size", int(abs(p) > .15)]])
D.stamp(old("groundswell")); f = D.ranked(limit=60); dump(OUT / "groundswell.json", D.file(f)); print(len(f), "findings"); [print(x["s"], x["k"], x["h"]) for x in f[:26]]
