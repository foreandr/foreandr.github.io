"""How topics move between podcasts. No AI: it counts words in episode titles and looks at who said them first.

 1. Take every episode title, and blank out the show's own name and the guests, so what is left is the subject.
 2. Count one, two and three word phrases by week. Keep phrases on many shows, not one show's catchphrase.
 3. A wave is a stretch of weeks where a phrase runs far above its own past, more than chance allows after
    counting every phrase tested. Phrases that turn up in the same episodes are merged.
 4. Line the shows up by the day each first used it. If a guest had already been on an earlier show in the
    wave, the topic probably travelled with them, so the two shows are joined.
 5. Early shows: which ones keep turning up near the front, wave after wave, allowing for how often they post.
Run: python collector/spread.py OUT DATES.json.gz"""
import collections, datetime as dt, gzip, json, math, re, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); from desk import dump, sig, med
C, DD = collections.Counter, collections.defaultdict; OUT = Path(sys.argv[1]); G = Path(__file__).resolve().parent.parent / "graph/data"
DATE = json.loads(gzip.decompress(Path(sys.argv[2]).read_bytes())); meta = json.loads((G / "meta.json").read_text()); S = meta["shows"]; AREA = [a["name"] for a in meta["areas"]]
N, E = {}, {}
for f in G.glob("p/*.json"):
    j = json.loads(f.read_text()); j = {str(j.get("id", f.stem[1:])): j} if f.stem[0] == "h" and "v" in j else j
    for k, o in j.items():
        if isinstance(o, dict) and "v" in o:
            if k.isdigit(): N[int(k)] = o["n"]
            for x in o["v"]: E[x[0]] = x
STOP = set("""a an and are as at be been but by can could did do does doing for from get gets getting go goes going got had has have he her here him his how i if in into is it its just like made make makes making me more most my no not of off on one or our out over own real really she should so some than that the their them then there these they this those through to too up us use using very was way we were what when where which who why will with won would you your yours about after all also am any back because before being best better big can't come day days don't even ever every everything first full good great he's i'm it's know last let let's life little live long look man many much must need never new next now nothing old only other part people right say says see still story take talk talks tell thing things think time today top truth two under until want wants what's while without woman women men work world year years yes yet you're ep eps episode podcast show interview feat ft featuring guest host hosts special edition season pt vol clip clips highlights bonus trailer live video videos official channel subscribe watch listen talking conversation discuss discusses discussion explains explained explain reveals reveal revealed reacts secrets secret ultimate guide tips ways keys lessons lesson journey stories power powerful dr prof professor sir mr mrs ms ceo founder author coach expert former star legend legendary comedian actor actress doctor phd md hour hours minute minutes min mins per vs w de la el en que y los las del un una con por para es se le les et des du der die das und von mit zu ist ki ka ke hai se ko aur mein kya nahi bhai yang dan di ini itu untuk dengan ka ang ng mga sa ay part1 part2 january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026 2027 behind inside against between around away again always another anything around ask asked become became becoming biggest hard help high honest happens happened happening left lost might million billion dollar dollars money thousand actually across keep start started starting stop stopped turn turned went change changed changing building build built find finding found give giving loves love feel feeling need needs home house someone something everyone anyone nobody why's here's there's that's who's isn't doesn't didn't aren't wasn't won't they're we're i've you've behind deep dive state future past king queen boss guy guys girl girls boy kid kids son daughter wife husband mom dad family friend friends name names number numbers true false wrong bad worst crazy insane wild weird funny huge small super true raw uncut uncensored week weeks weekly month months morning night weekend ready pressure sarah files holiday war attack cup waste unfiltered pod exclusive breaking update news latest special event conference summit keynote panel q&a ama roundtable debate""".split())
LITTLE = set("without within a an and are as at be been but by can could did do does for from get got had has have he her his how i if in into is it its me my no not of off on or our out over own s she should so than that the their them then there these they this those through to too up us was we were what when where which who why will with would you your yours about after because before being vs ep eps episode part pt podcast show feat ft guest host dr prof mr mrs ceo md phd minutes hour hours de la el en que y los las un una con por para es le les et des du der die das und von mit zu ka ke hai se ko aur di dan".split())
W = re.compile(r"[a-z0-9À-ɏ][a-z0-9À-ɏ'’\-]*[a-z0-9À-ɏ]|[a-z]"); low = lambda t: t.lower().replace("’", "'")
fight = {i for i, s in enumerate(S) if s.get("area") is not None and AREA[s["area"]] == "Fighting"}
own = [re.compile("|".join(re.escape(low(x)) for x in {s["name"], s["host"]} if len(x) > 3) or "$^") for s in S]
D0 = dt.date(1970, 1, 1); day = lambda d: (D0 + dt.timedelta(d)).isoformat()
eps = []                                                    # (day, show, id, words, guests, times the show's usual)
seen = set()
for v, x in E.items():
    d = DATE.get(v)
    if not d or x[6] in fight or x[6] >= len(S): continue
    t = own[x[6]].sub(" | ", low(x[1]))
    if (x[6], t, d // 4) in seen: continue                  # the same episode uploaded twice
    seen.add((x[6], t, d // 4))
    for g in x[7] if len(x) > 7 else []:
        n = low(N.get(g, ""))
        if len(n) > 3: t = t.replace(n, " | ")
        for q in n.split():
            if len(q) > 3: t = re.sub(r"\b" + re.escape(q) + r"\b", " | ", t)
    eps.append((d, x[6], v, t, x[7] if len(x) > 7 else [], x[5]))
eps.sort(); last = eps[-1][0]; per = C(e[0] // 7 for e in eps); wk1 = last // 7 - (1 if last % 7 < 6 else 0)
wk0 = next(w for w in sorted(per) if per[w] >= 250 and all(per[w + i] >= 250 for i in range(6))); WK = list(range(wk0, wk1 + 1)); base = np.array([per[w] for w in WK], float); print(len(eps), "dated episodes, waves from", day(wk0 * 7), "to", day(last), len(WK), "weeks")
FIRST = {q for q, n in C(low(n).split()[0] for n in N.values() if " " in n).items() if n >= 40}       # a bare first name is not a subject
G1 = DD(list)
for i, e in enumerate(eps):
    have = set()
    for bit in re.split(r"[|:;!?.,()\[\]\"“”/&+–—•]| - ", e[3]):
        w = [re.sub(r"'s$", "", q) for q in W.findall(bit)]
        for n in (1, 2, 3):
            for k in range(len(w) - n + 1):
                g = w[k:k + n]
                edge = STOP if n == 1 else LITTLE
                if g[0] in edge or g[-1] in edge or all(q in STOP for q in g) or any(len(q) < 2 or q.isdigit() for q in (g[0], g[-1])) or (n == 1 and g[0] in FIRST) or (n == 1 and len(g[0]) < 3 and g[0] != "ai"): continue
                have.add(" ".join(g))
    for g in have: G1[g].append(i)
cand = {g: l for g, l in G1.items() if len(l) >= 12 and len({eps[i][1] for i in l}) >= 9}; tested = len(cand); print(len(G1), "phrases,", tested, "on nine or more shows")
def tail(n, m):
    if n <= m: return 1.0
    t = math.exp(-m + n * math.log(m) - math.lgamma(n + 1)); s, i = t, n
    while t > s * 1e-12 and i < n + 4000: i += 1; t *= m / i; s += t
    return min(1.0, s)
cum = np.concatenate([[0], np.cumsum(base)]); waves = []
for g, l in cand.items():
    shows_ = C(eps[i][1] for i in l)
    if shows_.most_common(1)[0][1] > .4 * len(l): continue
    # one show counts once a week, so a daily show cannot make a wave alone
    c = np.zeros(len(WK)); one = {(eps[i][0] // 7 - wk0, eps[i][1]) for i in l}
    for w, _ in one:
        if 0 <= w < len(WK): c[w] += 1
    k = np.concatenate([[0], np.cumsum(c)]); best = None
    for span in (3, 6, 10):
        for a in range(12, len(WK) - span + 1):
            n = k[a + span] - k[a]
            if n < 9: continue
            b0 = max(0, a - 52); past = (k[a] - k[b0] + .7) / (cum[a] - cum[b0]); m = past * (cum[a + span] - cum[a]); r = n / m
            if r < 3: continue
            p = tail(int(n), m) * tested * len(WK) * 3
            if p < .001 and (best is None or p < best[0]): best = (p, a, span, r, int(n), m)
    if best: waves.append((best, g, l, c))
waves.sort(key=lambda x: (x[0][0], -x[0][4])); kept = []
for w in waves:                                             # merge phrases that are really the same subject
    s = {i for i in w[2] if w[0][1] <= eps[i][0] // 7 - wk0 < w[0][1] + w[0][2] + 8}; hit = None
    for o in kept:
        x = len(s & o["s"])
        a_, b_ = w[1].rstrip("s"), o["w"][1].rstrip("s")
        if x >= .4 * min(len(s), len(o["s"])) or a_ == b_: hit = o; break
    if hit: hit["also"].append((len(s), w[1]))
    else: kept.append({"w": w, "s": s, "also": []})
print(len(waves), "waves,", len(kept), "after merging")
CASE = {"ai": "AI", "ufo": "UFO", "ufos": "UFOs", "uap": "UAP", "uaps": "UAPs", "gpt": "GPT", "chatgpt": "ChatGPT", "gpt-5": "GPT-5", "glp-1": "GLP-1", "ice": "ICE", "uk": "UK", "usa": "USA", "cia": "CIA", "fbi": "FBI", "nba": "NBA", "nfl": "NFL", "wwe": "WWE", "openai": "OpenAI", "maga": "MAGA", "nato": "NATO", "eu": "EU"}
titles = DD(C)
def nice(g):
    if g in CASE: return CASE[g]
    if g not in titles:
        for i in G1[g][:60]:
            m = re.search(re.escape(g), low(E[eps[i][2]][1]))
            if m: s = E[eps[i][2]][1][m.start():m.end()]; titles[g][s] += 0 if s.isupper() and len(s) > 5 else 1
    t = max(titles[g].items(), key=lambda q: (q[1], q[0] != q[0].lower()))[0] if titles[g] else g; return CASE.get(t.lower(), t if t != t.lower() and not (t.isupper() and len(t) > 5) else " ".join(CASE.get(q, q) for q in g.split()))
YEARLY = re.compile(r"christmas|halloween|thanksgiving|easter|new year|valentine|ramadan|black friday|resolutions|super bowl|holiday|diwali|hanukkah|xmas|advent|world cup|oscars|^summer$"); PEOPLE = {low(n) for n in N.values()}
T = []; lead = DD(list); posts = C(e[1] for e in eps if e[0] // 7 >= wk0)
for o in kept:
    (p, a, span, r, n, m), g, l, c = o["w"]; names = [g] + [x for _, x in sorted(o["also"], reverse=True)]; long_ = [x for x in names if set(g.split()) < set(x.split()) and len(G1[x]) >= .55 * len(l)]; label = nice(max(long_, key=lambda x: len(G1[x])) if long_ else g)
    past = (sum(c[max(0, a - 52):a]) + .5) / max(1, cum[a] - cum[max(0, a - 52)]); s0 = a
    end = a + span
    while end < len(WK) and c[end] > 2 * past * base[end] and c[end] >= 2: end += 1
    span_ = sorted((i for i in l if (wk0 + s0) * 7 <= eps[i][0] < (wk0 + end) * 7)); first = {}
    for i in span_: first.setdefault(eps[i][1], i)
    run = sorted(first.values()); shows_n = len(run)
    if shows_n < 8: continue
    been = {}; path = []
    for i in run:
        d, s, v, _, gs, _ = eps[i]; via = next(((been[q], q) for q in gs if q in been and been[q] != s), (-1, -1)); path.append([s, d, v, via[0], via[1]])
        for q in gs: been.setdefault(q, s)
    # every appearance, not only first ones, can carry a topic on
    d0 = path[0][1]; ten = path[min(9, shows_n - 1)][1] - d0; ar = [S[q[0]].get("area") for q in path]; boost = [eps[i][5] for i in span_ if eps[i][5]]
    if shows_n >= 10:
        for rank, q in enumerate(path): lead[q[0]].append((rank / (shows_n - 1), label))
    T.append({"n": label, "season": int(bool(YEARLY.search(low(label)))), "who": int(low(label) in PEOPLE), "also": [nice(x) for x in names[1:5]], "eps": len(span_), "shows": shows_n, "times": round(r, 1), "d0": d0, "d1": eps[span_[-1]][0], "ten": ten, "c": [int(q) for q in c], "path": [[*q, E[q[2]][1][:110] if k < 60 else ""] for k, q in enumerate(path[:240])], "areas": [[AREA[k], n_] for k, n_ in C(x for x in ar if x is not None).most_common(5)], "guest": sum(1 for q in path if q[3] >= 0), "boost": sig(float(np.exp(np.mean(np.log(np.maximum(boost, .01))))), 3) if len(boost) > 7 else None, "left": sum(c[-4:]) / max(1, max(sum(c[i:i + 4]) for i in range(len(c) - 3)))})
for t in T: t["left"] = round(float(t["left"]), 2)
T.sort(key=lambda t: -t["shows"] * math.log(t["times"] + 1) * (.3 if t["season"] else 1))
# who is early, compared with shows that post as often
L = [(s, float(np.mean([q for q, _ in v])), len(v)) for s, v in lead.items() if len(v) >= 6]; early = []
if len(L) > 30:
    x = np.log([posts[s] for s, _, _ in L]); y = np.array([m for _, m, _ in L]); f = np.polyfit(x, y, 1); res = y - np.polyval(f, x)
    for (s, m, n), q in zip(L, res): early.append([s, round(m, 3), n, round(float(q * math.sqrt(n) / .29), 2)])       # .29 is the spread of a random place in line
    early.sort(key=lambda e: e[3])
dump(OUT / "topics.json", {"made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "wk0": wk0, "base": [int(b) for b in base], "tested": tested, "episodes": len(eps), "from": day(wk0 * 7), "to": day(last), "T": T[:400], "early": early[:40]})
print(len(T), "topics,", (OUT / "topics.json").stat().st_size, "bytes, early tested", len(L)); print([(S[e[0]]["name"], *e[1:]) for e in early[:10]])
for t in T[:50]: print(t["n"], "|", t["also"][:3], "|", t["eps"], "eps", t["shows"], "shows x", t["times"], day(t["d0"]), "to", day(t["d1"]), "ten in", t["ten"], "| guest", t["guest"], "| boost", t["boost"], "|", t["areas"][:2], "| first", S[t["path"][0][0]]["name"])
