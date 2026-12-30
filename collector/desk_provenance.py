"""Provenance's news desk: hunts through the X posts the news is citing. Usage: python collector/desk_provenance.py OUT [feed.json]"""
import collections, json, math, re, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); from desk import *
OUT = Path(sys.argv[1]); D = Desk("provenance"); BASE = "https://raw.githubusercontent.com/foreandr/foreandr.github.io/press-data/"
F = json.loads(Path(sys.argv[2]).read_text() if len(sys.argv) > 2 else fetch(BASE + "feed.json")); P = F["posts"]; NOW = F["updatedAt"]
import urllib.request
CN = {"US": "the United States", "GB": "the United Kingdom", "CA": "Canada", "IN": "India", "ES": "Spain", "CO": "Colombia", "MX": "Mexico", "PY": "Paraguay", "PK": "Pakistan", "AR": "Argentina", "FR": "France", "BR": "Brazil", "AU": "Australia", "DE": "Germany", "IT": "Italy", "JP": "Japan", "KR": "South Korea", "IL": "Israel", "IE": "Ireland", "NZ": "New Zealand", "ZA": "South Africa", "NG": "Nigeria", "KE": "Kenya", "PH": "the Philippines", "TR": "Turkey", "PL": "Poland", "NL": "the Netherlands", "UA": "Ukraine", "RU": "Russia", "GR": "Greece", "PT": "Portugal", "VE": "Venezuela", "CL": "Chile", "PE": "Peru", "EC": "Ecuador", "CU": "Cuba", "SE": "Sweden", "BE": "Belgium", "CH": "Switzerland", "AT": "Austria", "HU": "Hungary", "RO": "Romania", "BG": "Bulgaria", "RS": "Serbia", "HR": "Croatia", "CZ": "Czechia", "SK": "Slovakia", "AE": "the UAE", "SA": "Saudi Arabia", "QA": "Qatar", "EG": "Egypt", "TH": "Thailand", "VN": "Vietnam", "ID": "Indonesia", "MY": "Malaysia", "SG": "Singapore", "HK": "Hong Kong", "TW": "Taiwan", "CN": "China", "BD": "Bangladesh", "LK": "Sri Lanka", "DO": "the Dominican Republic", "PA": "Panama", "CR": "Costa Rica", "GT": "Guatemala", "HN": "Honduras", "SV": "El Salvador", "BO": "Bolivia", "UY": "Uruguay", "NP": "Nepal"}
c_ = lambda m: CN.get(m, m); Cap = lambda s: s[:1].upper() + s[1:]; bare = lambda s: c_(s).replace("the ", ""); quote = lambda p, n=90: re.sub(r"\s+", " ", p["excerpt"] or "").strip()[:n]
markets = collections.Counter(c["market"] for p in P for c in p["citations"]); tot = sum(markets.values()); SRC = "Provenance, public news sites and FxTwitter"; NOTE = "Only articles this site's crawler read. It covers about 3,400 publishers, not every one."
def said(p): q = quote(p); return f"“{q}{'…' if len(q) >= 90 else ''}”" if q else "The post is a picture or video."
def post(p): return {"post": p["id"], "url": p["url"]}
def by(p, n=10):
    c = collections.Counter(x["market"] for x in p["citations"]); return {"k": "bars", "rows": [[bare(m), k, int(m == "CA")] for m, k in c.most_common(n)], "u": ""}
D.tested("posts compared", len(P)); D.tested("articles compared", tot)
# what Canada is not running
for p in P:
    ms = {x["market"] for x in p["citations"]}
    if len(ms) >= 4 and "CA" not in ms and markets["CA"] >= 20 and NOW - p["posted"] < 5 * 86400 and "US" in ms:
        exp = len(p["citations"]) * markets["CA"] / tot
        D.add(f"gap:{p['id']}", "gap", "Canada", f"{len(ms)} countries ran @{p['author']}'s post. No Canadian outlet we read did", said(p) + f" {len(p['citations'])} articles so far. At Canada's usual share, about {max(1, round(exp))} would be Canadian.", by(p), .35 + min(.5, len(ms) / 24) * min(1, exp / 1.5), "Posts cited in four or more countries, checked against Canada's usual share of articles.", "Not found is not the same as not covered. An outlet can run the story without linking the post.", SRC, "gap", go=post(p))
# argued over
R = [p for p in P if p["likes"] >= 500 and p["replies"] >= 100 and p["articles"] >= 2]
if len(R) > 20:
    x = np.log10([p["likes"] for p in R]); y = np.log10([p["replies"] for p in R]); f = np.polyfit(x, y, 1); z = oddness(y - np.polyval(f, x))
    for i in np.argsort(-z)[:5]:
        p = R[i]
        if z[i] > 1.8: D.add(f"ratio:{p['id']}", "odd", "@" + p["author"], f"@{p['author']} got {p['replies'] / max(1, 10 ** np.polyval(f, x[i])):.0f} times the replies a post with that many likes usually gets", said(p) + f" {p['replies']:,} replies to {p['likes']:,} likes, cited in {p['articles']} articles.", {"k": "scatter", "x": "Likes", "y": "Replies", "xu": "", "yu": "", "log": [1, 1], "ids": "names", "names": ["@" + q["author"] for q in R], "p": [[q["likes"], q["replies"]] for q in R], "hi": [int(i)]}, smooth(z[i], 2.4), f"Compared with {len(R)} other posts the news cited.", "Many replies usually means an argument, but it can also be a giveaway or a bot swarm.", SRC, "ratio", go=post(p))
# loved by the press, ignored by everyone else; and the reverse
R = [p for p in P if p["likes"] >= 5]; x = np.log10([p["likes"] for p in R]); y = np.array([p["articles"] for p in R], float)
sc = lambda i: {"k": "scatter", "x": "Likes", "y": "Articles citing it", "xu": "", "yu": "", "log": [1, 1], "ids": "names", "names": ["@" + q["author"] for q in R], "p": [[q["likes"], q["articles"]] for q in R], "hi": [int(i)]}
for i in sorted(range(len(R)), key=lambda i: -y[i] / (x[i] + .5) ** 2)[:4]:
    p = R[i]
    if y[i] >= 6 and p["likes"] < 3000: D.add(f"press:{p['id']}", "odd", "@" + p["author"], f"{p['articles']} articles cite this post. It has {p['likes']:,} likes", said(p) + f" @{p['author']}, cited in {p['countries']} countr{'y' if p['countries'] == 1 else 'ies'}.", sc(i), .4 + min(.45, y[i] / 60), "Articles against likes for every post in the window.", "Often an official statement, which reporters need and nobody shares.", SRC, "press", go=post(p))
for i in sorted(range(len(R)), key=lambda i: -x[i])[:3]:
    p = R[i]
    if y[i] <= 2: D.add(f"quiet:{p['id']}", "odd", "@" + p["author"], f"{num(p['likes'])} likes, and only {p['articles']} article{'s' if p['articles'] > 1 else ''} cite{'' if p['articles'] > 1 else 's'} it", said(p) + f" By @{p['author']}.", sc(i), .45, "The most liked posts that almost no newsroom picked up.", NOTE, SRC, "quiet", go=post(p))
# who sets the agenda
A = collections.Counter(); AP = collections.Counter(); AM = collections.defaultdict(set)
for p in P: A[p["author"]] += len(p["citations"]); AP[p["author"]] += 1; AM[p["author"]] |= {c["market"] for c in p["citations"]}
top = A.most_common(9); share = sum(n for _, n in A.most_common(10)) / tot * 100
D.add("agenda", "gap", "Every country", f"Ten accounts are behind {share:.0f}% of the posts the news cited", f"{len(A):,} accounts were cited at least once. @{top[0][0]} leads with {top[0][1]} articles across {len(AM[top[0][0]])} countries.", {"k": "bars", "rows": [["@" + a, n, int(i == 0)] for i, (a, n) in enumerate(top)], "u": ""}, .45 + min(.4, share / 100), "Articles counted once for each post they cite.", NOTE, SRC, "agenda")
for m in ("CA", "GB", "IN", "ES", "MX", "FR"):
    c = collections.Counter(p["author"] for p in P for x in p["citations"] if x["market"] == m); n = sum(c.values())
    if n < 25: continue
    for a, k in c.most_common(12):
        rest = (A[a] - k) / max(1, tot - n)
        if k >= 4 and k / n > 6 * max(rest, .0005) and A[a] - k < k * 2: D.add(f"local:{m}:{a}", "odd", Cap(c_(m)), f"{Cap(c_(m))}'s press cites @{a} {'and almost nobody else does' if A[a] - k <= 1 else 'far more than anyone else'}", f"{k} of the {A[a]} articles citing them are from {c_(m)}.", {"k": "pie", "rows": [[Cap(bare(m)), k, 1], ["Everywhere else", max(0, A[a] - k)]], "u": ""}, (.5 if m == "CA" else .3) + min(.25, k / 50), "Share of the country's citations against everyone else's.", NOTE, SRC, "local:" + m); break
# spread
for p in P:
    t = sorted(x["seenAt"] for x in p["citations"])
    if len(t) < 15: continue
    h = [max(0, (a - p["posted"]) / 3600) for a in t]; last = max(6, int(h[-1]) + 1); cum = [sum(1 for a in h if a <= k) for k in range(0, last + 1)]; half = next(k for k, v in enumerate(cum) if v >= len(h) / 2); late = sum(1 for a in t if a > NOW - 12 * 3600)
    if late >= 4 and late / len(t) > .25: D.add(f"grow:{p['id']}", "trend", "@" + p["author"], f"Still spreading: {late} new articles in 12 hours on @{p['author']}'s post", said(p) + f" {len(t)} articles in all.", {"k": "line", "x0": 0, "u": "", "s": [{"n": "Articles so far, by hour", "v": cum, "hi": 1}]}, .5 + min(.4, late / 40), "Counts when the crawler read each article.", "The crawler runs a few times a day, so the steps are its visits.", SRC, "grow", go=post(p))
# one headline, many outlets
W = collections.defaultdict(set)
for p in P:
    for x in p["citations"]:
        k = re.sub(r"\W+", " ", re.split(r"\s[|\-–—]\s", x["title"] or "")[0].lower()).strip()
        if len(k) > 30: W[(k, p["id"])].add((x["domain"], x["title"], x["market"]))
for (k, i), s in sorted(W.items(), key=lambda q: -len(q[1]))[:6]:
    if len(s) < 5: continue
    p = next(q for q in P if q["id"] == i); t = re.split(r"\s[|\-–—]\s", next(iter(s))[1])[0]; D.add(f"copy:{i}:{k[:30]}", "odd", "Every country", f"{len(s)} outlets ran the same headline word for word", f"“{t[:110]}” It cites @{p['author']}.", {"k": "pie", "rows": [["Shared this headline", len(s), 1], ["Wrote their own", max(0, len({x['domain'] for x in p['citations']}) - len(s))]], "u": ""}, .4 + min(.4, len(s) / 40), "Headlines compared after removing punctuation and the outlet's name.", "Usually one wire story or one owner, not copying.", SRC, "copy", go=post(p))
# old posts back in the news
for p in P:
    age = (min(x["seenAt"] for x in p["citations"]) - p["posted"]) / 86400
    if age > 30 and p["articles"] >= 2: D.add(f"old:{p['id']}", "odd", "@" + p["author"], f"A post from {time.strftime('%B %Y', time.gmtime(p['posted']))} is back in the news", said(p) + f" By @{p['author']}, cited in {p['articles']} articles this week.", by(p), .4 + min(.35, p["articles"] / 20), "", "", SRC, "old", go=post(p))
D.stamp(old("provenance")); f = D.ranked(limit=60); dump(OUT / "provenance.json", D.file(f)); print(len(f), "findings"); [print(x["s"], x["k"], x["h"]) for x in f[:26]]
