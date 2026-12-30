"""Colloquy's news desk: hunts through who talks to whom. Usage: python collector/desk_colloquy.py OUT"""
import collections, json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); from desk import *
OUT = Path(sys.argv[1]); D = Desk("colloquy"); G = Path(__file__).resolve().parent.parent / "graph/data"; meta = json.loads((G / "meta.json").read_text()); SHOW = S0 = dict(enumerate(meta["shows"])); SRC = "Colloquy, public YouTube pages"
N, vids, app = {}, {}, collections.defaultdict(list)
for f in G.glob("p/*.json"):
    for k, v in json.loads(f.read_text()).items():
        if not isinstance(v, dict): continue
        N[int(k)] = (v["n"], v["h"])
        for x in v["v"]: app[int(k)].append(x); vids.setdefault(x[0], (x[1], x[2], x[3], x[4], x[5], x[6]))
year = lambda d: 1970 + d / 365.2425; fight = {k for k, s in SHOW.items() if s.get("area") is not None and meta["areas"][s["area"]]["name"] == "Fighting"}; talk = {k: v for k, v in vids.items() if v[5] in SHOW and v[5] not in fight and v[2] and v[1]}; y1 = max(int(year(v[2])) for v in talk.values()); name = lambda i: N[i][0] if i in N else "someone"; show = lambda i: SHOW[i]["name"] if i in SHOW else "?"; who = lambda *i: {"who": [name(j) for j in i]}
print(len(N), "people", len(vids), "videos", len(talk), "podcast episodes, newest year", y1); D.tested("people compared", len(N)); D.tested("videos compared", len(vids)); NOTE = "Finds people from titles and descriptions, so some guests are missed."
YS = list(range(y1 - 9, y1 + 1)); hosts = {s["p"] for s in meta["shows"]}
# who is suddenly everywhere, who has gone quiet
tr = {}
for i, l in app.items():
    if i in hosts or i not in N: continue
    c = collections.Counter(int(year(x[3])) for x in l if x[3] and x[6] not in fight)
    if sum(c.values()) >= 8: tr[i] = c
if tr:
    ids = list(tr); a = np.array([tr[i][y1] for i in ids], float); b = np.array([(tr[i][y1 - 1] + tr[i][y1 - 2]) / 2 for i in ids]); g = a.sum() / max(1, b.sum()); z = (a - b * g) / np.sqrt(np.maximum(b * g, 1) + 1)
    ch = lambda i: {"k": "line", "x0": YS[0], "u": "", "s": [{"n": name(i), "v": [tr[i][y] for y in YS], "hi": 1}]}
    for j in np.argsort(-z)[:60]:
        i = ids[j]
        places = len({x[6] for x in app[i] if x[3] and int(year(x[3])) == y1 and x[6] not in fight})
        if a[j] >= 6 and z[j] > 2.5 and places >= 4: D.add(f"up:{slug(name(i))}", "trend", name(i), f"{name(i)}: {a[j]:.0f} episodes in {y1}, up from {'almost none' if b[j] < 1 else format(b[j], '.0f')}", f"On {places} different shows. " + (f"They averaged {b[j]:.0f} a year over the two years before." if b[j] >= 1 else "They were on almost none in the two years before."), ch(i), smooth(z[j], 5) * .9, f"Compared with {len(ids):,} regular guests and how much podcasts grew overall.", "Names come from titles, so this may be someone the episodes are about, not a guest. Watch one before using it.", SRC, "up", go=who(i))
    for j in np.argsort(z)[:5]:
        i = ids[j]
        if b[j] >= 8 and a[j] <= b[j] * .25: D.add(f"down:{slug(name(i))}", "trend", name(i), f"{name(i)} has all but stopped doing podcasts", f"{a[j]:.0f} episode{'s' if a[j] != 1 else ''} in {y1}, against {b[j]:.0f} a year in the two years before.", ch(i), smooth(-z[j], 4) * .7, f"Compared with {len(ids):,} regular guests.", NOTE, SRC, "down", go=who(i))
# guests who lift a show
gu = []
for i, l in app.items():
    r = [x[5] for x in l if x[5] and x[6] not in fight and SHOW.get(x[6], {}).get("p") != i]; s = {x[6] for x in l if x[5] and x[6] not in fight and SHOW.get(x[6], {}).get("p") != i}
    if i not in hosts and len(s) >= 5: gu.append((i, float(np.exp(np.mean(np.log(np.maximum(r, .01))))), len(s), sum(1 for q in r if q > 1) / len(r), len(r)))
if len(gu) > 30:
    base = med([g[1] for g in gu]); D.tested("guests against each show's usual audience", len(gu)); samp = sorted(gu, key=lambda g: -g[4])[:260]
    def sc(i):
        S = samp + [g for g in gu if g[0] == i and g not in samp]; return {"k": "scatter", "x": "Episodes as a guest", "y": "Views against the show's usual", "xu": "", "yu": "", "log": [1, 1], "ids": "names", "names": [name(g[0]) for g in S], "p": [[g[4], sig(g[1], 3)] for g in S], "hi": [next(k for k, g in enumerate(S) if g[0] == i)]}
    for i, r, s, w, n in sorted(gu, key=lambda g: -math.log(g[1]) * math.sqrt(g[2]))[:7]:
        if r > 2 and w > .7: D.add(f"lift:{slug(name(i))}", "better", name(i), f"{name(i)} pulls {r:.1f} times a show's usual audience", f"Across {n} episodes on {s} different shows. {w * 100:.0f}% of them beat the show's own normal.", sc(i), .45 + min(.45, math.log(r) * math.sqrt(s) / 16), "Each episode is measured against the typical episode of the same show, so big shows get no advantage.", "Shows may invite people right when they are in the news.", SRC, "lift", go=who(i))
    for i, r, s, w, n in sorted(gu, key=lambda g: math.log(g[1]) * math.sqrt(g[2]))[:3]:
        if r < .7 and w < .35 and n >= 8: D.add(f"drag:{slug(name(i))}", "odd", name(i), f"{name(i)} is booked often, but those episodes run below the show's usual", f"{n} episodes on {s} shows, typically {r * 100:.0f}% of the usual views.", sc(i), .38, "Each episode is measured against the typical episode of the same show.", "Newer episodes have had less time to collect views.", SRC, "drag", go=who(i))
# pairs
for a, an, b, bn, n, r, v in meta["best"][:14]:
    if n >= 3 and v >= 15000 and a not in fight: D.add(f"pair:{slug(an)}:{slug(bn)}", "odd", f"{an} and {bn}", f"Put {an} and {bn} together and views go up {r:.0f} times", f"{n} videos together, {num(v)} views in the middle one.", {"k": "bars", "rows": [["Together", sig(r, 3), 1], ["The show's usual", 1]], "u": ""}, .35 + min(.35, math.log(r) / 12) + min(.2, n / 25), "Measured against each show's own typical video.", "Few videos, so one hit can carry it.", SRC, "pair", go=who(a, b))
for a, an, b, bn, n in meta["rivals"][:3]: D.add(f"rival:{slug(an)}:{slug(bn)}", "record", "Fighting", f"{an} and {bn} have fought {n} times", "No two fighters in these records met more often." if n == meta["rivals"][0][4] else "Among the most repeated fights on record here.", None, .34, "", "", "Colloquy, published fight results", "rival", go=who(a, b))
# the whole field
by = collections.defaultdict(list)
for v in talk.values(): by[int(year(v[2]))].append(v)
ok = [y for y in range(y1 - 10, y1 + 1) if len(by[y]) > 150]
if len(ok) > 4:
    L = [med([v[3] for v in by[y] if v[3]]) for y in ok]; D.add("length", "trend", "Every show", f"Podcast episodes got {'longer' if L[-1] > L[0] else 'shorter'}: {L[0]:.0f} minutes in {ok[0]}, {L[-1]:.0f} in {ok[-1]}", f"The middle episode of each year, from {len(talk):,} episodes.", {"k": "line", "x0": ok[0], "u": "minutes", "s": [{"n": "Middle episode", "v": [sig(x, 3) for x in L], "hi": 1}]}, .42 + min(.3, abs(math.log(L[-1] / L[0]))), "", "The mix of shows changes from year to year.", SRC, "length")
    q = [0, 20, 40, 60, 90, 150, 1e9]; lab = ["Under 20 min", "20 to 40", "40 to 60", "60 to 90", "90 to 150", "Over 150"]; R = [(v[3], v[4]) for v in talk.values() if v[3] and v[4]]; m = [med([r for t, r in R if q[i] <= t < q[i + 1]] or [0]) for i in range(6)]; b = int(np.argmax(m)); D.add("best-length", "link", "Every show", f"Episodes {'over 150' if b == 5 else 'of ' + lab[b]} minutes beat their show's usual most" if b else "Short clips beat full episodes", f"The middle one gets {m[b]:.2f} times its show's normal views. The weakest length gets {min(m):.2f}.", {"k": "bars", "rows": [[l, sig(x, 3), int(i == b)] for i, (l, x) in enumerate(zip(lab, m))], "u": ""}, .5, f"{len(R):,} episodes, each against its own show's typical one.", "", SRC, "length", checks=[["Measured inside each show, so big shows do not skew it", 1]])
per = np.sort([len({x[6] for x in l}) for i, l in app.items() if i not in hosts])[::-1]; k = max(1, len(per) // 100); s = per[:k].sum() / per.sum() * 100; D.add("few", "gap", "Every show", f"1% of guests take {s:.0f}% of the seats", f"{k:,} people out of {len(per):,}. The busiest has been on {per[0]} different shows.", {"k": "pie", "rows": [["The busiest 1%", sig(float(s), 3), 1], ["Everyone else", sig(float(100 - s), 3)]], "u": "%"}, .55, "Counts the number of different shows each person appeared on.", NOTE, SRC, "few")
# shows gaining or losing their audience
sh = collections.defaultdict(lambda: collections.defaultdict(list))
for v in talk.values(): sh[v[5]][int(year(v[2]))].append(v[1])
mv = []
for s_, y in sh.items():
    a, b = y.get(y1, []), y.get(y1 - 2, []) + y.get(y1 - 1, [])
    if len(a) >= 10 and len(b) >= 15 and med(b) > 3000 and med(a) > 50: mv.append((s_, med(a) / med(b), med(a), med(b), {k: med(q) for k, q in y.items() if len(q) >= 5}))
if len(mv) > 20:
    z = oddness(np.log([max(m[1], .01) for m in mv])); D.tested("shows against their own past", len(mv)); usual = med([m[1] for m in mv])
    for j in list(np.argsort(-z)[:4]) + list(np.argsort(z)[:3]):
        s_, r, a, b, h = mv[j]
        if abs(z[j]) < 1.8: continue
        D.add(f"show:{slug(show(s_))}", "better" if r > 1 else "worse", show(s_), f"{show(s_)} {'is drawing ' + format(r, '.1f') + ' times' if r > 1 else 'is down to ' + format(r * 100, '.0f') + '% of'} the views it used to", f"{num(a)} for the middle episode in {y1}, against {num(b)} in the two years before. The usual show sits at {usual * 100:.0f}%.", {"k": "line", "x0": YS[0], "u": "", "s": [{"n": show(s_), "v": [h.get(y) for y in YS], "hi": 1}]}, smooth(abs(z[j]), 2.6) * .85, f"Compared with {len(mv)} shows.", "New episodes have had less time to collect views, so rises are more solid than falls.", SRC, "show" + ("up" if r > 1 else "down"), go={"show": SHOW[s_]["p"]})
if (OUT / "topics.json").exists():                           # waves of one topic crossing many shows, from spread.py
    Q = json.loads((OUT / "topics.json").read_text()); D.tested("phrases tested for a wave", Q["tested"]); iso = lambda d: __import__("datetime").date.fromordinal(719163 + d); say = lambda d: f"{iso(d):%B} {iso(d).day}, {iso(d).year}"
    for t in [t for t in Q["T"] if not t["season"]][:24]:
        k0 = max(0, t["d0"] // 7 - Q["wk0"] - 8); k1 = min(len(t["c"]), t["d1"] // 7 - Q["wk0"] + 5); fresh = t["left"] >= .35 and t["d1"] >= Q["wk0"] * 7 + len(t["c"]) * 7 - 21; a0 = S0[t["path"][0][0]]["name"]
        D.add(f"wave:{t['n'].lower()}", "trend", "Spreading now" if fresh else "Spread between shows", f"“{t['n']}” went from one show to {t['shows']} in {max(1, round((t['path'][-1][1] - t['d0']) / 7))} weeks", f"{a0} had it first, on {say(t['d0'])}. Ten shows had it within {t['ten']} days.", {"k": "line", "x0": iso((Q["wk0"] + k0) * 7 + 3).toordinal() / 365.2425, "step": 7 / 365.2425, "u": "shows a week", "s": [{"n": t["n"], "v": t["c"][k0:k1], "hi": 1}]}, .42 + min(.4, t["shows"] / 110 + math.log(t["times"]) / 14) + (.12 if fresh else 0), f"One of {Q['tested']:,} phrases tested. It ran {t['times']:.0f} times above its own past.", "Read from episode titles, so earlier mentions inside an episode are missed. First here means first among the shows on this map.", SRC, "wave", go={"topic": t["n"]})
D.stamp(old("colloquy")); f = D.ranked(limit=60); dump(OUT / "colloquy.json", D.file(f)); print(len(f), "findings"); [print(x["s"], x["k"], x["h"]) for x in f[:30]]
