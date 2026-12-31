"""Federal contracts for the news desk: every contract over $10,000 that departments publish (about 1.3 million rows, updated daily).
Run: python collector/desk_contracts.py OUT [contracts.csv]     Writes OUT/contracts.json, which desk_sentience.py adds to the Canada stories.

What it asks, by department:
 limit    do contracts given out without competition pile up just under $40,000, the most a department may usually spend on services that way (Government Contracts Regulations, section 6)?
 split    did one company get many such contracts in a year from one office, each under the limit?
 grow     did a contract end up many times its first price?
 closed   is a department handing out far more without competition than it used to?
 onebid   how often does an open competition draw a single bid?
None of these is proof of anything wrong. Vendors that look like a person's name are left out."""
import collections, csv, io, re, sys, urllib.request
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); from desk import *
OUT = Path(sys.argv[1]); D = Desk("contracts"); C, DD = collections.Counter, collections.defaultdict
URL = "https://open.canada.ca/data/dataset/d8f85d91-7dec-4fd1-8055-483b77225d8b/resource/fac950c0-00d5-4ec1-a4d3-9cbebf98a305/download/contracts.csv"
SRC = "Government of Canada, proactive disclosure of contracts over $10,000"; NOT = "Departments type these in themselves, and some rows are wrong or late."
def rows():
    f = open(sys.argv[2], "rb") if len(sys.argv) > 2 else urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 foreandr.github.io"}), timeout=300)
    yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig", errors="replace", newline=""))
def money(x):
    try: return float(x.replace(",", "").replace("$", ""))
    except (ValueError, AttributeError): return None
firm = re.compile(r"\b(inc|ltd|ltee|ltée|limited|corp|corporation|company|co|llp|lp|llc|group|groupe|consult\w*|services?|solutions?|systems?|canada|institute|associates|partners|technolog\w*|technologies|international|society|hospital|foundation|centre|center|media|studio|research|engineering|enterprises?|laborator\w*|gmbh|plc|sa|ag|bv|ulc)\b", re.I)
low = DD(list); every = DD(list); deals = {}; ORG = {}; year = DD(lambda: DD(lambda: [0.0, 0.0])); bids = DD(lambda: DD(lambda: [0, 0])); seen = set(); n = 0; newest = ""
for r in rows():
    d = r["contract_date"]; o = r["owner_org"]
    if not ("2016" <= d[:4] <= time.strftime("%Y")) or len(d) != 10: continue
    n += 1; ORG[o] = r["owner_org_title"].split("|")[0].strip(); v, first, more = money(r["contract_value"]), money(r["original_value"]), money(r["amendment_value"]) or 0; how = r["solicitation_procedure"]; y = int(d[:4]); newest = max(newest, d)
    k = (o, r["procurement_id"] or r["reference_number"])
    if v and first and first > 0:
        q = deals.setdefault(k, [first, v, r["vendor_name"], d, r["description_en"], d, r["instrument_type"]])
        if d < q[3]: q[0], q[3] = first, d
        if v > q[1]: q[1] = v; q[5] = d
    if k in seen or not first: continue                                   # one row per contract from here: later rows are amendments
    seen.add(k)
    if r["instrument_type"] not in ("C", ""): continue
    if how in ("TC", "OB", "TN", "AC", "ST") and first < 5e9: year[o][y][0] += first; year[o][y][1] += first * (how == "TN")
    if how in ("TC", "OB") and r["number_of_bids"].isdigit() and int(r["number_of_bids"]): bids[o][y][0] += 1; bids[o][y][1] += r["number_of_bids"] == "1"
    if how == "TN" and y >= 2020 and first < 60000:
        low[o].append((first, y, r["commodity_type"]))
        if 20000 <= first <= 40000 and firm.search(r["vendor_name"]) and not re.search(r"universit|college|hospital", r["vendor_name"], re.I) and r["commodity_type"] == "S": every[o, re.sub(r"[^a-z0-9]+", " ", r["vendor_name"].lower()).strip()].append((d, first, r["vendor_name"], r["description_en"]))
print(n, "rows,", len(seen), "contracts,", len(ORG), "departments, newest", newest, flush=True); NOW = int(newest[:4]); full = NOW - 1                # departments report a quarter or two late, so the newest year is never complete
assert n > 800000, "the file came back short"; D.tested("federal contracts read", len(seen))
own = dict(scope="canada", iso="CA")

days = lambda d: __import__("datetime").date.fromisoformat(d).toordinal()
def limit():
    k = [v for l in low.values() for v, y, t in l if y >= NOW - 3 and t == "S"]; h = [sum(a * 1000 <= v < a * 1000 + 1000 for v in k) for a in range(30, 50)]; under, over = sum(39000 <= v <= 40000 for v in k), sum(40000 < v <= 41000 for v in k); D.tested("departments checked against the $40,000 limit", len(low))
    if over and under / over > 3: D.add("buy:limit", "odd", "Canada", f"Federal contracts with no competition pile up just under the $40,000 limit", f"Since {NOW - 3}, {under:,} service contracts came in between $39,000 and $40,000, and {over:,} in the next thousand up.", {"k": "bars", "u": "", "rows": [[f"${a}K to ${a + 1}K", c, int(a == 39)] for a, c in zip(range(30, 50), h)]}, .9, "Counted by first value, services only. Contracts won in open competition show no such cliff.", "Staying under the limit is allowed. It is a problem only if work was sliced up to fit.", SRC, "buy:limit", **own)
    base = sum(39000 <= v <= 40000 for v in k) / max(1, sum(25000 <= v < 55000 for v in k))
    for o, l in low.items():
        s = [v for v, y, t in l if y >= NOW - 3 and 25000 <= v < 55000 and t == "S"]; a = sum(39000 <= v <= 40000 for v in s)
        if len(s) < 60: continue
        p = a / len(s); z = (p - base) / (base * (1 - base) / len(s)) ** .5
        if z > 5 and p > 1.6 * base: D.add(f"buy:limit:{slug(ORG[o])}", "odd", ORG[o], f"{p * 100:.0f}% of {ORG[o]}'s mid-size contracts without competition land in the last $1,000 under the limit", f"{a} of {len(s)} service contracts from $25,000 to $55,000 since {NOW - 3}. Across government it is {base * 100:.0f}%.", {"k": "bars", "u": "%", "rows": [[ORG[o][:20], sig(p * 100, 3), 1], ["All departments", sig(base * 100, 3)]]}, .5 + min(.25, z / 60), f"The odds of this by chance are tiny: {z:.0f} standard errors from the rest.", "A department that buys many small studies can end up here honestly. " + NOT, SRC, "buy:limit", **own)
def split():
    D.tested("company and department pairs checked for repeat contracts", len(every))
    for (o, _), l in every.items():
        l.sort(); best = []; i = 0
        for j in range(len(l)):
            while days(l[j][0]) - days(l[i][0]) > 365: i += 1
            if j - i + 1 > len(best): best = l[i:j + 1]
        t = sum(x[1] for x in best); close = sum(x[1] >= 35000 for x in best)
        if len(best) < 6 or t < 180000 or close < 4 or best[-1][0] < f"{NOW - 2}": continue
        name = best[-1][2]; D.add(f"buy:split:{slug(ORG[o], 24)}:{slug(name, 24)}", "odd", ORG[o], f"{ORG[o]} gave one company {len(best)} contracts in a year without competition, each under $40,000", f"{name}: {num(t, '$')} in all, {best[0][0]} to {best[-1][0]}. {close} were for $35,000 or more.", {"k": "bars", "u": "$", "rows": [[x[0], round(x[1])] for x in best[:10]]}, .55 + min(.3, len(best) / 60 + t / 3e6), "One company, one department, any twelve months, first values only.", "Separate jobs, or orders under one arrangement, can look like this. The contracts themselves would settle it.", SRC, "buy:split", **own)
def grow():
    l = [(q[1] / q[0], q, k) for k, q in deals.items() if q[0] >= 100000 and q[1] - q[0] >= 5e6 and q[5] >= f"{NOW - 1}" and q[6] in ("C", "A") and firm.search(q[2])]; D.tested("contracts checked for growth", len(deals))
    for m, q, (o, pid) in sorted(l, key=lambda x: -x[0] * min(1, x[1][1] / 5e7))[:25]:
        if m >= 6 and m < 400: D.add(f"buy:grow:{slug(ORG[o], 20)}:{slug(pid, 20)}", "worse", ORG[o], f"A {num(q[0], '$')} federal contract is now worth {num(q[1], '$')}", f"{ORG[o]}, {q[2]}, signed {q[3]}. For: {q[4][:90].lower()}.", {"k": "bars", "u": "$", "rows": [["First price", q[0]], ["Now", q[1], 1]]}, .45 + min(.35, m / 100 + q[1] / 1e9), f"{m:.0f} times its first price.", "Some contracts are meant to grow, with the first value covering only a first stage. " + NOT, SRC, "buy:grow", **own)
def closed():
    D.tested("departments compared with their own past", len(year))
    for o, Y in year.items():
        a = Y.get(full); b = [Y[y] for y in range(full - 4, full) if y in Y and Y[y][0] > 0]
        if not a or a[0] < 2e7 or len(b) < 4: continue
        p, q = a[1] / a[0], [x[1] / x[0] for x in b]; m = sum(x[1] for x in b) / sum(x[0] for x in b)
        if p > max(q) + .12 and p > 1.8 * m: D.add(f"buy:closed:{slug(ORG[o])}", "worse", ORG[o], f"{ORG[o]} gave out {p * 100:.0f}% of its contract money without competition in {full}", f"It was {m * 100:.0f}% over the four years before. {num(a[1], '$')} of {num(a[0], '$')}.", {"k": "line", "x0": full - 4, "u": "%", "s": [{"n": ORG[o], "v": [sig(x * 100, 3) for x in q + [p]], "hi": 1}]}, .5 + min(.3, (p - m) * .6), "By first value of new contracts, each year.", "One very large contract can move a whole year.", SRC, "buy:closed", **own)
def onebid():
    tot = [sum(b[y][i] for b in bids.values() if y in b) for y in range(full - 5, full + 1) for i in (0, 1)]; s = [tot[i + 1] / max(1, tot[i]) * 100 for i in range(0, 12, 2)]; D.tested("departments checked for single bids", len(bids))
    if tot[-2] > 3000: D.add("buy:onebid", "worse" if s[-1] > s[0] + 2 else "trend", "Canada", f"{s[-1]:.0f}% of open federal competitions drew only one bid in {full}", f"It was {s[0]:.0f}% in {full - 5}. {tot[-1]:,} of {tot[-2]:,} contracts.", {"k": "line", "x0": full - 5, "u": "%", "s": [{"n": "One bid", "v": [sig(x, 3) for x in s], "hi": 1}]}, .5 + min(.2, abs(s[-1] - s[0]) / 60), "Contracts marked competitive with a bid count filled in.", "Many rows leave the number of bids blank.", SRC, "buy:onebid", **own)
    for o, b in bids.items():
        a = b.get(full, [0, 0]); g = s[-1] / 100
        if a[0] >= 60 and a[1] / a[0] > max(.5, 2 * g): D.add(f"buy:onebid:{slug(ORG[o])}", "odd", ORG[o], f"{a[1] / a[0] * 100:.0f}% of {ORG[o]}'s open competitions drew a single bid", f"{a[1]} of {a[0]} contracts in {full}. Across government it is {g * 100:.0f}%.", {"k": "bars", "u": "%", "rows": [[ORG[o][:20], sig(a[1] / a[0] * 100, 3), 1], ["All departments", sig(g * 100, 3)]]}, .5 + min(.2, a[0] / 1500), "Contracts marked competitive with a bid count filled in.", "Orders under an existing arrangement can be logged as one bid. " + NOT, SRC, "buy:onebid", **own)
for f in (limit, split, grow, closed, onebid):
    k = len(D.all)
    try: f(); print(f.__name__, len(D.all) - k, flush=True)
    except Exception as e: print("::warning::", f.__name__, repr(e)[:200], flush=True)
dump(OUT / "contracts.json", {**D.file(D.ranked(limit=60)), "topics": {i: f["topic"] for i, f in D.all.items()}, "newest": newest}); print(len(D.all), "findings")
