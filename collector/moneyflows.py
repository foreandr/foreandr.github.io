"""Builds Money Flows: who runs what, who pays whom. Reads what moneyflows_get.py downloaded.
Run: python collector/moneyflows.py RAW OUT
Organisations join on official numbers first (UEI, EIN, BN, FEC id), then on one plain spelling of the name.
People are never joined across organisations on a name alone: the page lists those as unconfirmed.
Home addresses, birth dates, postcodes and small donors are never written out.
"""
import calendar, csv, gzip, io, json, math, re, subprocess, sys, time, zipfile, xml.etree.ElementTree as ET
from collections import Counter as C, defaultdict as DD
from pathlib import Path
import numpy as np
from moneyflows_names import key, nice, person, plain, who, HAND
from desk import Desk, dump, num
csv.field_size_limit(1 << 26); RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2]); T0 = time.time(); say = lambda *a: print(f"[{time.time() - T0:5.0f}s]", *a, flush=True)
J = lambda n: json.loads((RAW / n).read_text()); BIG = {b.upper() for _, b in HAND}
KINDS = ["Company", "Nonprofit", "Government body", "Party or PAC", "Politician", "Person", "Intelligence agency", "Country", "Union or trade group", "Lobbying firm", "Funding law"]
CO, NP, GOV, PAC, POL, PER, INT, NAT, UNI, LOB, LAW = range(11)
# how two things can be linked: name, currency, words from the first to the second, words from the second to the first
TYPES = [["contract", "$", "paid for work", "got contracts from"], ["grant", "$", "gave grants to", "got grants from"], ["gift", "$", "gave to", "got money from"], ["politics", "$", "gave to", "got donations from"], ["for", "$", "spent supporting", "was backed by"], ["against", "$", "spent opposing", "was opposed by"], ["runs", "", "helps run", "is run by"], ["lobby", "$", "paid to lobby", "lobbied for"], ["office", "", "holds office in", "includes"], ["part", "", "is part of", "includes"], ["ca_contract", "C$", "awarded contracts to", "got contracts from"], ["ca_gift", "C$", "gave to", "got money from"], ["uk_gift", "£", "donated to", "got donations from"], ["staff", "$", "had staff who gave to", "got donations from staff of"], ["works", "", "listed as employer", "is listed as employer by"],
 ["uni", "$", "had people or groups who paid", "reported money from"], ["agent", "", "is represented in the US by", "works in the US for"], ["from", "", "is from", "is home to"], ["wb", "$", "paid, with World Bank money,", "got World Bank-funded work from"], ["eulobby", "€", "spent on lobbying", "was lobbied by"], ["buy", "$", "bought shares in", "had shares bought by"], ["sell", "$", "sold shares in", "had shares sold by"],
 ["law", "", "set the budget of", "was funded by"], ["yes", "", "voted for", "passed with votes from"], ["no", "", "voted against", "was opposed by"], ["lend", "$", "financed contracts in", "had contracts financed by"], ["holds", "$", "holds shares in", "has shares held by"]]
TX = {t[0]: i for i, t in enumerate(TYPES)}
nodes, at = [], {}; edges = DD(lambda: [0.0, 0])
def node(i, name, kind, sub="", place=""):
    if i not in at: at[i] = len(nodes); nodes.append({"id": i, "n": name, "k": kind, "s": sub, "p": place, "x": {}})
    return at[i]
def link(a, b, t, amt=0, n=1):
    if a == b: return
    e = edges[(a, b, TX[t])]; e[0] += amt or 0; e[1] += n
# every link keeps the records it came from, and what it was worth each year
CITE, YRS_ = DD(list), DD(C); Y0, Y1 = 2016, time.gmtime().tm_year; PAST = Path(sys.argv[3]) if len(sys.argv) > 3 else RAW / "past"
def cite(a, b, t, w, *ref):
    if a is not None and b is not None and a != b: CITE[(a, b, TX[t])].append((w or 0, ref))
def when(a, b, t, y, v):
    y = int(y) if str(y).isdigit() else 0
    if a is not None and b is not None and a != b and Y0 <= y <= Y1 and v: YRS_[(a, b, TX[t])][y] += v
def past(n): return json.load(gzip.open(PAST / n)) if (PAST / n).exists() else None
byname = {}                                    # plain name -> node, for organisations only
def org(name, kind=CO, sub="", place="", make=True):
    k = key(name)
    if not k or len(k) < 3: return None
    if k in byname: return byname[k]
    if not make: return None
    byname[k] = node("o:" + k, NICE.get(k) or nice(name), kind, sub, place); return byname[k]
NICE = {"RTX": "RTX (Raytheon)", "HII": "HII", "BAE SYSTEMS": "BAE Systems", "L3HARRIS TECHNOLOGIES": "L3Harris", "GE AEROSPACE": "GE Aerospace", "SPACEX": "SpaceX", "THE CIGNA GROUP": "Cigna", "UNITEDHEALTH GROUP": "UnitedHealth", "SAIC": "SAIC", "IBM": "IBM", "KBR": "KBR", "V2X": "V2X", "AT&T": "AT&T", "CACI INTERNATIONAL": "CACI", "TRIWEST HEALTHCARE ALLIANCE": "TriWest", "UPS": "UPS", "CGI": "CGI", "MCKESSON": "McKesson", "FEDEX": "FedEx", "AEROVIRONMENT": "AeroVironment", "QINETIQ": "QinetiQ", "JPMORGAN CHASE": "JPMorgan Chase", "T-MOBILE": "T-Mobile", "BLACKROCK": "BlackRock", "THE HOME DEPOT": "Home Depot", **{k: k.title() for k in ("BOEING", "LOCKHEED MARTIN", "NORTHROP GRUMMAN", "GENERAL DYNAMICS", "HONEYWELL", "LEIDOS", "BOOZ ALLEN HAMILTON", "PALANTIR TECHNOLOGIES", "ANDURIL INDUSTRIES", "AMAZON", "GOOGLE", "META", "MICROSOFT", "ORACLE", "KOCH", "DELOITTE", "ACCENTURE", "HUMANA", "PFIZER", "WALMART", "COMCAST", "VERIZON", "BLUE ORIGIN")}}

# ================= nonprofits =================
best = {}; OLDORG, OLDGIFT = {}, C()
for f in sorted((RAW / "irs").glob("*.jsonl")):
    for l in open(f):
        o = json.loads(l); b = best.get(o["ein"]); k_ = (o["ein"], o["end"][:4])
        if k_ not in OLDORG and (o["rev"] >= 1e8 or o["ast"] >= 5e8 or o["gave"] >= 1e7) and not (o["gave"] > 5e7 and o["gave"] > 2 * (o["rev"] + o["ast"])):
            OLDORG[k_] = [o["rev"], o["ast"], o["gave"], o.get("gov", 0)]
            for g in o["g"]:
                if g[2] >= 50000: OLDGIFT[(*k_, g[0] if re.fullmatch(r"\d{9}", g[0]) else "", g[1], g[3])] += g[2]
        if not b or (o["end"], o["rev"]) >= (b["end"], b["rev"]): best[o["ein"]] = o
for o in best.values():                        # typing slips: nobody gives away several times what they have
    if o["gave"] > 5e7 and o["gave"] > 2 * (o["rev"] + o["ast"]): o["gave"] = 0; o["g"] = []
say("nonprofit returns", len(best))
keep = {e for e, o in best.items() if o["rev"] >= 1e8 or o["ast"] >= 5e8 or o["gave"] >= 1e7}
SEC = {"501c3": "Charity", "501c4": "Advocacy group", "501c5": "Union", "501c6": "Trade group", "foundation": "Foundation"}
def einnode(e, name="", st=""):
    if "e:" + e in at: return at["e:" + e]
    o = best.get(e); k = key(o["n"] if o else name, False); s = (SEC.get(o["sec"], "Nonprofit") if o else "Nonprofit"); i = node("e:" + e, nice(o["n"] if o else name), UNI if s in ("Union", "Trade group") else NP, s, o["st"] if o else st)
    if o: nodes[i]["x"].update({"rev": o["rev"], "ast": o["ast"], "gave": o["gave"], "gov": o.get("gov", 0), "end": o["end"], "ein": e})
    if k not in BIG and not re.search(r"\b(VEBA|BENEFITS?|WELFARE|EMPLOYEES?|HEALTH PLAN|RETIREES?)\b", k): byname.setdefault(k, i)
    return i
for e in sorted(keep, key=lambda e: -best[e]["rev"]): einnode(e)
# grants carry a tax number on some forms and only a name on others
place = {}
for e, o in best.items(): place.setdefault((key(o["n"], False), o["st"]), e)
NEWS = set(); NW = re.compile(r"JOURNALIS|NEWSROOM|PRO ?PUBLICA|\bNEWS\b|PUBLIC (RADIO|MEDIA|BROADCASTING)|INVESTIGATIVE REPORTING")
for f in sorted(RAW.glob("eo[1-4].csv")):
    for r in csv.reader(open(f, encoding="latin1")):
        if r[0] != "EIN" and (r[26][:3] in ("A32", "A33", "A34") or NW.search(r[1])) and not re.search(r"CHURCH|MINISTR|GOSPEL|BIBLE|CHRISTIAN", r[1]): NEWS.add(r[0])
gr = C(); grn = {}
for e in keep:
    for g in best[e]["g"]:
        if g[2] < 25000: continue
        t = g[0] if re.fullmatch(r"\d{9}", g[0]) and g[0] != "000000000" else place.get((key(g[1], False), g[3]))
        if not t or t == e: continue
        gr[(e, t)] += g[2]; grn.setdefault(t, (g[1], g[3]))
inc = C()
for (a, b), v in gr.items(): inc[b] += v
for (a, b), v in gr.items():
    if (v >= 1e6 and (b in keep or inc[b] >= 1e7)) or (b in NEWS and inc[b] >= 5e5 and v >= 5e4):
        j = einnode(b, *grn[b]); link(einnode(a), j, "gift", v); cite(einnode(a), j, "gift", v, "n", a, best[a]["end"], round(v))
        if b in NEWS: nodes[j]["x"]["news"] = 1; nodes[j]["s"] = "News or media nonprofit"
for y in range(2019, Y1 - 1):
    q = past(f"irs_{y}.json.gz")
    for e, yr, n, st, *v in (q or {}).get("orgs", []): OLDORG.setdefault((e, yr), v)
    fresh_ = {(g[0], g[1]) for g in OLDGIFT}
    for e, yr, e2, n, st, v in (q or {}).get("gifts", []):
        if (e, yr) not in fresh_: OLDGIFT[(e, yr, e2, n, st)] += v
for (e, yr, e2, n, st), v in OLDGIFT.items():
    if "e:" + e not in at: continue
    t = e2 if e2 and e2 != "000000000" else place.get((key(n, False), st))
    if not t or t == e: continue
    a = at["e:" + e]; b = at.get("e:" + t); b = b if b is not None else einnode(t, n, st) if v >= 1e7 else None
    if b is not None: when(a, b, "gift", yr, v); (a, b, TX["gift"]) in edges or cite(a, b, "gift", v, "n", e, yr, v)
for (e, yr), v in OLDORG.items():
    if "e:" + e in at and yr.isdigit() and Y0 <= int(yr) <= Y1: nodes[at["e:" + e]]["x"].setdefault("yr", {})[yr] = v
OLDGIFT.clear(); OLDORG.clear(); gr.clear(); grn.clear()
for e, o in best.items():                      # the grants are in the graph now, and memory is short
    o["g"] = ()
    if "e:" + e not in at: o["p"] = ()
say("after nonprofits", len(nodes), len(edges))

# ================= US government money =================
S, PARENT, EXEC = J("us_spend.json"), J("us_parents.json"), J("us_execs.json"); FY = S["fy"]; YEAR = {(a, k): y for a, k, y, *_ in S.get("years", [])}
US = node("us", "United States government", GOV, "Government", "US"); LABEL = {"Washington Headquarters Services": "Pentagon headquarters", "USTRANSCOM": "US Transportation Command"}
def agency(n, top=None):
    i = node("g:" + n, LABEL.get(n, n), GOV, "US agency", "US"); p = US if not top or top == n else agency(top); link(i, p, "part"); return i
SKIP = re.compile(r"MISCELLANEOUS FOREIGN|REDACTED|MULTIPLE RECIPIENTS|MULTIPLE FOREIGN|UNDISCLOSED|INDIVIDUAL RECIP|PRIVATE INDIVIDUAL|DOMESTIC AWARDEE"); subs = DD(C); spent = C()
def recipient(rid, rn, kind, make=True):
    p = PARENT.get(rid); own = key(rn); types = p[5] if p else []; st = p[6] if p else ""
    label = rn if own in BIG or not p or not p[2] else p[2]; k = key(label)
    gv = any("government" in t for t in types) or re.search(r"\b(STATE OF|DEPARTMENT|COMMONWEALTH|COUNTY|CITY OF|TRANSIT AUTHORITY|TREASURY|GOVERNMENT OF)\b", rn.upper())
    if k not in byname and own in byname and nodes[byname[own]]["p"] == st: k = own; label = rn
    if k in byname and nodes[byname[k]]["id"].startswith("e:") and nodes[byname[k]]["p"] and st and nodes[byname[k]]["p"] != st: i = node("u:" + k + st, nice(label), GOV if gv else CO, "", st)     # same name, different state: not the same body
    elif not make and k not in byname: return None, own, k
    elif gv and k not in byname: i = org(label, GOV, "State or local government" if st else "Government", st or (p[7].title() if p and p[7] else ""))
    else: i = org(label, NP if any("nonprofit" in t or "higher_education" in t for t in types) else CO, "Contractor" if kind == "contract" else "Grant recipient", (p[7].title() if p and p[7] and p[7] != "UNITED STATES" else st) or "")
    return i, own, k
for tier, name, top, kind, rid, rn, uei, amt in S["rows"]:
    if amt < 1e6 or SKIP.search(rn.upper()) or (tier == "toptier" and top == "Department of Defense" and kind == "contract"): continue
    i, own, k = recipient(rid, rn, kind)
    if i is None: continue
    g_ = agency(name, top); link(g_, i, kind, amt); spent[(i, kind)] += amt; cite(g_, i, kind, amt, "u", rid, YEAR.get((name, kind), FY), nice(rn), round(amt))
    if own != k: subs[i][nice(rn)] += amt
for y in range(Y0, FY + 1):
    for tier, name, top, kind, rid, rn, amt in past(f"spend_{y}.json.gz") or []:
        if SKIP.search(rn.upper()): continue
        i, *_ = recipient(rid, rn, kind, amt >= 5e7)
        if i is not None: g_ = agency(name, top); when(g_, i, kind, y, amt); (g_, i, TX[kind]) in edges or cite(g_, i, kind, amt, "u", rid, y, nice(rn), amt)
say("after spending", len(nodes), len(edges))

# ================= people who run things =================
NOTAPERSON = re.compile(r"(?i)\b(LLC|INC|BANK|TRUST|N\.A|GROUP|RETURNS?|HEALTH|SYS|SYSTEMS?|FOUNDATION|HOSPITALS?|SCHEDULE|VACANT|EXECUTIVES?|ASSOC\w*|SEE|STATEMENT|VARIOUS|NONE)\b|\d")
team = DD(list)                                # node -> [name, title, pay, source]
for rid, v in EXEC.items():
    p = PARENT.get(rid); i = byname.get(key(p[0]) if key(p[0]) in BIG else key(p[2] or p[0])) if p else None
    if i is not None: team[i] += [[person(n), "Top-paid executive" + ("" if key(p[0]) == key(p[2] or p[0]) else ", " + nice(p[0])), a, "usa:" + v["award"]] for n, a in v["o"] if not NOTAPERSON.search(n)]
ROLE = re.compile(r"(?i)\b(CEO|CHIEF EXEC|PRESIDENT|CHANCELLOR|EXEC\w* DIR|CHAIR|FOUNDER)"); NOTTOP = re.compile(r"(?i)VICE|\bVP\b|\bSVP\b|\bEVP\b|FORMER|PAST|ASSISTANT|ASSOC|FINANC|DIVISION|MARKET PRES|REGION")
for i, d in enumerate(nodes):
    if d["id"][:2] != "e:" or d["id"][2:] not in best: continue
    o = best[d["id"][2:]]; ps = [p for p in o["p"] if not p[4] and not NOTAPERSON.search(p[0])]; lead = lambda p: (bool(ROLE.search(p[1])) and not NOTTOP.search(p[1])) * (2 if re.search(r"(?i)CEO|CHIEF EXEC", p[1]) else 1)
    team[i] += [[person(p[0]), nice(p[1]) if p[1] == p[1].upper() else p[1], p[2], "irs+" if len(p) > 5 and p[5] else "irs"] for p in sorted(ps, key=lambda p: (-lead(p), -p[2]))[:30]]

# ================= US politics =================
def rows(z, m): return csv.reader(io.TextIOWrapper(zipfile.ZipFile(RAW / z).open(m), "latin1"), delimiter="|", quoting=csv.QUOTE_NONE)
PARTY = {"REP": "Republican", "DEM": "Democrat", "IND": "Independent", "LIB": "Libertarian", "GRE": "Green"}; cand = {r[0]: r for r in rows("cn.zip", "cn.txt")}; com = {r[0]: r for r in rows("cm.zip", "cm.txt")}; person_of = {}
HOUSE, SENATE, WH = (node("g:" + n, n, GOV, "US Congress" if n != "White House" else "US president's office", "US") for n in ("House of Representatives", "US Senate", "White House"))
for q in (HOUSE, SENATE, WH): link(q, US, "part")
off = {}                                       # official rosters say who holds office; the crosswalk only adds the FEC numbers
hx = ET.parse(RAW / "house.xml").getroot(); names = {c.get("comcode"): c.findtext("committee-fullname") for c in hx.iter("committee") if c.get("type") or c.findtext("committee-fullname")}
for m in hx.iter("member"):
    f = m.find("member-info")
    if f is None or not f.findtext("bioguideID"): continue
    off[f.findtext("bioguideID")] = [f.findtext("official-name"), f.findtext("party"), f"{m.findtext('statedistrict')}", HOUSE, [c.get("comcode") for c in m.iter("committee") if c.get("comcode")]]
for m in ET.parse(RAW / "senate.xml").getroot().iter("member"): off[m.findtext("bioguide_id")] = [f"{m.findtext('first_name')} {m.findtext('last_name')}", m.findtext("party"), m.findtext("state"), SENATE, []]
FULL = {"R": "Republican", "D": "Democrat", "I": "Independent", "ID": "Independent"}
def politician(i, n, p, place, body=None):
    q = node(i, n, POL, f"{p}, {'senator' if body == SENATE else 'representative' if body == HOUSE else 'candidate'}", place); nodes[q]["x"]["party"] = p[:1]
    if body is not None: link(q, body, "office"); cite(q, body, "office", 1, "x", "Official list of members", "https://clerk.house.gov/Members" if body == HOUSE else "https://www.senate.gov/senators/")
    return q
for l in J("legislators.json"):
    b = l["id"]["bioguide"]
    if b in off:
        n, p, pl, body, cs = off[b]; q = politician("b:" + b, n, FULL.get(p, p), pl, body); nodes[q]["x"]["com"] = [names[c] for c in cs if names.get(c)]
        for f in l["id"].get("fec", []): person_of[f] = q
        nodes[q]["x"]["sex"] = l["bio"].get("gender", ""); nodes[q]["x"]["age"] = int((time.time() - calendar.timegm(time.strptime(l["bio"]["birthday"], "%Y-%m-%d"))) / 31556952) if l["bio"].get("birthday") else 0
for l in J("executive.json"):
    t = l["terms"][-1]
    if t["end"] > time.strftime("%Y-%m-%d"):
        q = node("x:" + l["id"].get("bioguide", l["name"]["last"]), f"{l['name'].get('nickname') or l['name']['first']} {l['name']['last']}", POL, f"{t['party']}, {'president' if t['type'] == 'prez' else 'vice-president'}", "US"); nodes[q]["x"]["party"] = t["party"][:1]; link(q, WH, "office")
        for f, c in cand.items():
            if f[0] == "P" and who(c[1]) == who(nodes[q]["n"]): person_of[f] = q
        if t["type"] == "prez": person_of["P80001571"] = q
got = C(); P2 = []
for r in rows("pas2.zip", "itpas2.txt"):
    if r[5] in ("24K", "24Z", "24E", "24F", "24A", "24N") and r[18] != "X" and r[16]:
        v = float(r[14] or 0); P2.append((r[0], r[16], "politics" if r[5] in ("24K", "24Z") else "against" if r[5] in ("24A", "24N") else "for", v)); got[r[16]] += v
# Spending by outside groups is in two files. The summary lags by weeks around an election; the notices skip small early sums. Take the fuller one for each group, candidate and side.
NOTE = list(csv.DictReader(open(RAW / "ie.csv", encoding="latin1"))); redone = {r["prev_file_num"] for r in NOTE if r["prev_file_num"] and r["prev_file_num"] != r["file_num"]}; I1, I2 = C(), C()
for r in NOTE:
    if r["file_num"] not in redone and r["spe_id"] in com and r["cand_id"] and r["sup_opp"] in ("S", "O") and r["fec_election_yr"] in ("", str(time.gmtime().tm_year + time.gmtime().tm_year % 2)):
        try: I1[(r["spe_id"], r["cand_id"], "for" if r["sup_opp"] == "S" else "against")] += float(r["exp_amo"] or 0)
        except ValueError: pass
for c, k, t, v in P2:
    if t != "politics": I2[(c, k, t)] += v
P2 = [q for q in P2 if q[2] == "politics"] + [(*q, max(I1[q], I2[q])) for q in {*I1, *I2}]; got = C()
for c, k, t, v in P2: got[k] += v
say("outside spending", round(sum(I2.values()) / 1e6), "in the summary,", round(sum(I1.values()) / 1e6), "in the notices")
def cnode(c):
    if c in person_of: return person_of[c]
    r = cand.get(c)
    if not r or got[c] < 5e5: return None
    person_of[c] = politician("f:" + c, person(r[1]), PARTY.get(r[2], "Other party"), r[4]); return person_of[c]
JUNK = {"", "NONE", "N/A", "NA", "NOT APPLICABLE"}; comof = {}
def committee(c, make=True):
    if c in comof: return comof[c]
    r = com.get(c); i = None
    if not r: return None
    typ, des, kind, conn, cid = r[9], r[8], r[12], r[13].strip(), r[14]
    if des in "PA" and cid and typ in "HSP": i = cnode(cid)
    elif kind in ("C", "T", "L", "M", "W", "V") and conn.upper() not in JUNK and des not in "JD" and typ not in "O": i = org(conn, CO if kind == "C" else UNI, "Company" if kind == "C" else {"L": "Union", "T": "Trade group", "M": "Membership group"}.get(kind, "Group"), "", make)
    elif make: i = node("k:" + c, nice(r[1]), PAC, {"O": "Super PAC", "X": "Party committee", "Y": "Party", "Z": "Party committee", "V": "Hybrid PAC", "W": "Hybrid PAC"}.get(typ, "Joint fundraising" if des == "J" else "Leadership PAC" if des == "D" else "PAC"), r[6]); nodes[i]["x"]["party"] = {"REP": "R", "DEM": "D"}.get(r[10], ""); nodes[i]["x"]["fec"] = c
    if i is not None or make: comof[c] = i
    return i
ctot = C()
for c, k, t, v in P2: ctot[c] += v
for c, k, t, v in P2:
    b = cnode(k)
    if b is None or ctot[c] < 1e5: continue
    a = committee(c)
    if a is not None and v: link(a, b, t, v); cite(a, b, t, v, "p" if t == "politics" else "i", c, k, t, round(v), com[c][1])
say("after PACs", len(nodes), len(edges))
def lean(c):
    r = com.get(c)
    if not r: return "O"
    p = (cand.get(r[14]) or [0, 0, r[10]])[2] if r[14] else r[10]
    if c in comof and comof[c] is not None and nodes[comof[c]]["x"].get("party") in ("R", "D"): return nodes[comof[c]]["x"]["party"]
    return {"REP": "R", "DEM": "D"}.get(p, "O")
LEAN = {c: lean(c) for c in com}; IN, BACK = {b"10", b"11", b"15", b"15C", b"15E", b"30", b"31", b"32", b"30E", b"31E", b"32E"}, {b"20Y", b"21Y", b"22Y"}; CONDUIT = {b"C00401224", b"C00694323"}
big, orgs, staff, emp = DD(C), DD(C), DD(C), {}; NOJOB = re.compile(r"^(NOT EMPLOYED|RETIRED|SELF|NONE|UNEMPLOYED|N A|NA|HOMEMAKER|STUDENT|INFORMATION REQUESTED|REQUESTED|ENTREPRENEUR|INVESTOR|DISABLED)\b"); seen = 0
p = subprocess.Popen(["unzip", "-p", str(RAW / "indiv.zip"), "itcont.txt"], stdout=subprocess.PIPE, bufsize=1 << 20)
for b in p.stdout:
    r = b.split(b"|"); t = r[5]
    if r[18] == b"X" or r[0] in CONDUIT or not (t in IN or t in BACK): continue
    try: v = float(r[14])
    except ValueError: continue
    if t in BACK: v = -abs(v)
    seen += 1; e = r[11]; c = r[0].decode()
    if r[6] == b"IND" or r[6] == b"CAN" or not r[6]:
        if e:
            i = emp.get(e, -2)
            if i == -2:
                s = e.decode("latin1"); k = key(s); i = emp[e] = -1 if NOJOB.match(plain(s)) or len(k) < 3 else byname.get(k, -1)
            if i >= 0: staff[i][c] += v
        if abs(v) >= 1000: big[(r[7].decode("latin1"), r[9].decode(), e)][c] += v
    elif abs(v) >= 5000: orgs[r[7].decode("latin1")][c] += v
say("donation records read", seen, "large donors", len(big), "groups", len(orgs))
grp = DD(list)
for (n, st, e), cs in big.items():
    w = who(n)
    if " " in w: grp[w].append((n, st, e, cs))
def same(l):
    """Entries under one first and last name are one person if they share a state or an employer, or if both gave a million or more."""
    out = []
    for x in sorted(l, key=lambda x: -sum(x[3].values())):
        k = key(x[2].decode("latin1"))
        for q in out:
            if x[1] in q["st"] or (sum(x[3].values()) >= 1e6 and sum(q["c"].values()) >= 1e6) or (k and not NOJOB.match(k) and k in q["e"]): break
        else: q = {"n": C(), "st": C(), "e": C(), "c": C(), "raw": C()}; out.append(q)
        s = sum(x[3].values()); q["n"][x[0]] += s; q["st"][x[1]] += s; q["c"].update(x[3]); q["raw"][x[2].decode("latin1")] += s
        if k and not NOJOB.match(k): q["e"][k] += s
    return out
def lean3(cs): o = C(); [o.update({LEAN.get(c, "O"): v}) for c, v in cs.items()]; return [round(o[x]) for x in "DRO"]
donors = []; DON = {}
for w, l in grp.items():
    if sum(sum(x[3].values()) for x in l) < 1e5: continue
    for q in same(l):
        s = sum(q["c"].values())
        if s < 1e5: continue
        nm = person(q["n"].most_common(1)[0][0]); st = q["st"].most_common(1)[0][0]; i = node(f"d:{w}:{st}", nm, PER, "Political donor", st); x = nodes[i]["x"]; x["given"] = round(s); x["lean"] = lean3(q["c"]); x["job"] = nice(q["raw"].most_common(1)[0][0]) if q["raw"] else ""; donors.append(i); [DON.setdefault((w, s_), i) for s_ in q["st"]]
        for c, v in q["c"].items():
            if v < 25000: continue
            b = committee(c)
            if b is not None: link(i, b, "politics", v); cite(i, b, "politics", v, "d", c, q["n"].most_common(1)[0][0], round(v))
        # the donor's own filing names the employer; same name on that employer's own list of leaders means the same person
        for k, v in q["e"].most_common(3):
            o = byname.get(k)
            if o is not None: link(i, o, "runs" if any(who(m[0]) == w for m in team[o]) else "works"); x["same"] = 1; cite(i, o, "runs" if (i, o, TX["runs"]) in edges else "works", 1, "d", max(q["c"], key=q["c"].get), q["n"].most_common(1)[0][0], 0)
cmname = {}
for c, v in com.items(): cmname.setdefault(key(v[1], False), c)
for n, cs in orgs.items():
    s = sum(cs.values())
    if s < 2.5e5 or n in ("ACTBLUE", "WINRED"): continue
    c0 = cmname.get(key(n, False)) or cmname.get(key(n, False) + " PAC"); i = committee(c0) if c0 else None
    if i is None: i = org(n, CO, "Political donor")
    if i is None: continue
    nodes[i]["x"]["given"] = nodes[i]["x"].get("given", 0) + round(s)
    for c, v in cs.items():
        b = committee(c)
        if b is not None and v >= 25000: link(i, b, "politics", v); cite(i, b, "politics", v, "d", c, n, round(v))
for i, cs in staff.items():
    s = sum(cs.values())
    if s < 1e4: continue
    nodes[i]["x"]["staff"] = lean3(cs)
    for c, v in cs.most_common(5):
        if v >= 1e5: b = committee(c); b is not None and (link(i, b, "staff", v), cite(i, b, "staff", v, "s", c, nodes[i]["n"], round(v)))
for c, i in list(comof.items()):               # leadership PACs and joint funds point at the politician they serve
    if i is not None and nodes[i]["id"][:2] == "k:" and com[c][14] in person_of: link(person_of[com[c][14]], i, "runs"); cite(person_of[com[c][14]], i, "runs", 1, "x", "Committee registration", f"https://www.fec.gov/data/committee/{c}/")
big.clear(); grp.clear(); emp.clear(); orgs.clear(); staff.clear(); P2.clear(); NOTE.clear()
# ---- earlier cycles, and this one by calendar year ----
def oldgroup(n, make):
    c0 = cmname.get(key(n, False)) or cmname.get(key(n, False) + " PAC"); return committee(c0) if c0 else org(n, CO, "Political donor", "", make)
for cy in range(2016, Y1 + 2, 2):
    q = past(f"fec_{cy}.json.gz")
    if not q: continue
    for c, v in q["cm"].items(): com.setdefault(c, [c, v[0], "", "", "", "", v[7], "", v[1], v[2], v[3], "", v[4], v[5], v[6]]); cmname.setdefault(key(v[0], False), c)
    for c, v in q["cn"].items(): cand.setdefault(c, [c, v[0], v[1], "", v[2]])
    ct = C(); [ct.update({k: v}) for c, k, t, y, v in q["pay"]]; [got.__setitem__(k, max(got[k], v if v >= 2e6 else 0)) for k, v in ct.items()]
    for c, k, t, y, v in q["pay"]:
        b = cnode(k)
        if b is None or c not in com: continue
        a = committee(c, v >= 2.5e5)
        if a is None: continue
        if (a, b, TX[t]) in edges or v >= 25000: when(a, b, t, y, v); (a, b, TX[t]) in edges or cite(a, b, t, v, "p" if t == "politics" else "i", c, k, t, v, com[c][1], cy)
    for grp_, per_ in (("people", 1), ("groups", 0)):
        for k, (n, cs) in q[grp_].items():
            tot = sum(cs.values())
            if per_: w, st = k.split("|"); i = DON.get((w, st)); i = i if i is not None else (node(f"d:{w}:{st}", person(n), PER, "Political donor", st) if tot >= 1e6 and " " in w else None); i is not None and DON.setdefault((w, st), i)
            else: i = None if n in ("ACTBLUE", "WINRED") else oldgroup(n, tot >= 1e6)
            if i is None: continue
            for cyr, v in cs.items():
                c, y = cyr.split("|"); b = committee(c, tot >= 1e6) if c in com else None
                if b is not None and v > 0 and y.isdigit() and ((i, b, TX["politics"]) in edges or v >= 1e5): when(i, b, "politics", y, v); (i, b, TX["politics"]) in edges or cite(i, b, "politics", v, "d", c, n, v, cy)
say("after donors", len(nodes), len(edges), "donors", len(donors))

# ================= arms makers =================
import openpyxl
wb = openpyxl.load_workbook(RAW / "sipri.xlsx", read_only=True); AY = max(int(s) for s in wb.sheetnames if s.isdigit()); hist = DD(dict); NAT_OF = {}
for y in range(AY - 9, AY + 1):
    if str(y) not in wb.sheetnames: continue
    hd = None
    for r in wb[str(y)].iter_rows(values_only=True):
        if hd is None:
            if r and str(r[0]).startswith("Rank"): hd = [next(i for i, h in enumerate(r) if h and re.match(p, str(h).strip())) for p in ("Rank", r"Company", r"Country", rf"Arms (revenues|sales) \(?{y}")]
            continue
        try: rk, n, c, v = (r[k] for k in hd)
        except IndexError: continue
        if isinstance(rk, (int, float)) and n and isinstance(v, (int, float)): hist[re.sub(r"\s+", " ", str(n)).strip()][y] = [int(rk), v]; NAT_OF[str(n).strip()] = str(c)
for n, h in hist.items():
    if AY not in h: continue
    i = org(n, CO, "Arms maker", NAT_OF.get(n, "")); x = nodes[i]["x"]; x["arms"] = round(h[AY][1] * 1e6); x["armsrank"] = h[AY][0]; x["armsh"] = [[y, round(v[1])] for y, v in sorted(h.items())]; nodes[i]["p"] = NAT_OF.get(n, nodes[i]["p"]); nodes[i]["n"] = NICE.get(key(n)) or re.sub(r"\s+(Corp|Inc|Ltd)\.?$", "", n)
    nodes[i]["s"] = "Arms maker"; nodes[i]["k"] = CO
say("arms makers", sum("arms" in d["x"] for d in nodes))

# ================= Canada =================
CA = node("ca", "Government of Canada", GOV, "Government", "Canada"); ys = sorted({int(re.search(r"\d{4}", f.name)[0]) for f in RAW.glob("ca_ident_*.csv")}); cid, cfin = {}, {}
rd = lambda f: csv.DictReader(open(RAW / f, encoding="utf-8-sig", errors="replace"))
for y in ys:
    for r in rd(f"ca_ident_{y}.csv"): cid[r["BN"]] = r
    for r in rd(f"ca_financial_d_and_schedule_6_{y}.csv"): cfin[r["BN"]] = (y, r)
f0 = lambda s: float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s or "") else 0.0
rev = {b: f0(r.get("4700")) for b, (y, r) in cfin.items()}; cakeep = {b for b, v in rev.items() if v >= 5e7 and b in cid}
def canode(b):
    if "c:" + b in at: return at["c:" + b]
    r = cid[b]; i = node("c:" + b, nice(r["Legal Name"]), NP, {"A": "Public foundation", "B": "Private foundation"}.get(r["Designation"], "Charity"), "Canada"); nodes[i]["k"] = GOV if re.match(r"(?i)government|province of|city of|town of|corporation of the", r["Legal Name"]) else NP; nodes[i]["x"].update({"crev": round(rev.get(b, 0)), "bn": b, "end": cfin[b][1]["FPE"] if b in cfin else ""}); byname.setdefault(key(r["Legal Name"], False), i); return i
for b in cakeep: canode(b)
gifts = {}
for y in ys:
    q = DD(float)
    for r in rd(f"ca_qualified_donees_{y}.csv"): q[(r["BN"], r["Donee BN"])] += f0(r["Total Gifts"])
    done = {a for a, _ in q}; gifts = {k: v for k, v in gifts.items() if k[0] not in done}; gifts.update(q)
for (a, b), v in gifts.items():
    if v >= 1e6 and a in cid and b in cid: link(canode(a), canode(b), "ca_gift", v); cite(canode(a), canode(b), "ca_gift", v, "q", a, cfin[a][1]["FPE"] if a in cfin else "", round(v)); when(canode(a), canode(b), "ca_gift", (cfin[a][1]["FPE"] if a in cfin else "")[:4], v)
cd = DD(list)
for y in ys:
    q = DD(list)
    for r in rd(f"ca_directors_{y}.csv"):
        if "c:" + r["BN"] in at and not r["End Date"]: q[r["BN"]].append([person(f"{r['First Name']} {r['Last Name']}"), nice(r["Position"].upper()), 0, "cra"])
    cd.update(q)
for b, l in cd.items(): team[at["c:" + b]] += sorted(l, key=lambda p: not re.search(r"(?i)CHAIR|PRESID", p[1]))[:30]
pc = {}; last = max(r for r in (x["reporting_period"][:9] for x in rd("ca_contracts.csv")) if re.fullmatch(r"\d{4}-\d{4}", r) and int(r[:4]) <= time.gmtime().tm_year); CFY = (f"{int(last[:4]) - 1}-{last[:4]}", last)
for r in rd("ca_contracts.csv"):
    if r["reporting_period"][:9] in CFY:
        k = (r["owner_org"], r["procurement_id"] or r["reference_number"], key(r["vendor_name"])); q = pc.get(k)
        if not q or r["reporting_period"] >= q[0]: pc[k] = (r["reporting_period"], r["vendor_name"], r["owner_org_title"].split(" | ")[0], f0(r["contract_value"]), r["owner_org"] + "," + r["reference_number"], r["contract_date"])
cv, cn = C(), {}
cr = DD(list)
for (o, _, k), (p_, v, d, a, ref, dt) in pc.items(): cv[(d, k)] += a; cn.setdefault(k, v); cr[(d, k)].append((a, ref, dt))
for (d, k), v in cv.items():
    if v >= 5e6 and len(k) > 2 and not re.search(r"REDACTED|WITHHELD|VARIOUS|NOT DISCLOSED|CONFIDENTIAL", k):
        a = node("cg:" + d, d if "Canad" in d else d + " (Canada)", GOV, "Canadian department", "Canada"); link(a, CA, "part"); i = org(cn[k], CO, "Contractor", "Canada"); i is not None and (link(a, i, "ca_contract", v), [cite(a, i, "ca_contract", q[0], "c", q[1], q[2], round(q[0])) for q in sorted(cr[(d, k)], reverse=True)[:3]])
ph = {}
for r in rd("ca_contracts.csv"):
    if r["contract_date"][:4] >= str(Y0):
        k = key(r["vendor_name"]); q = (r["owner_org"], r["procurement_id"] or r["reference_number"], k)
        if k in byname and (q not in ph or r["reporting_period"] >= ph[q][0]): ph[q] = (r["reporting_period"], r["owner_org_title"].split(" | ")[0], f0(r["contract_value"]), r["contract_date"][:4], r["owner_org"] + "," + r["reference_number"], r["contract_date"])
hv = C(); hr = {}
for (o, _, k), (p_, d, v, y, ref, dt) in ph.items(): hv[(d, k, y)] += v; hr[(d, k)] = max(hr.get((d, k), (0,)), (v, ref, dt))
for (d, k, y), v in hv.items():
    if v >= 5e6 and "cg:" + d in at: a, i = at["cg:" + d], byname[k]; when(a, i, "ca_contract", y, v); (a, i, TX["ca_contract"]) in edges or cite(a, i, "ca_contract", v, "c", hr[(d, k)][1], hr[(d, k)][2], round(hr[(d, k)][0]))
ph.clear()
PMC = node("cg:Cabinet", "Cabinet of Canada", GOV, "Ministers", "Canada"); COM_ = node("cg:Commons", "House of Commons of Canada", GOV, "Parliament", "Canada"); link(PMC, CA, "part"); link(COM_, CA, "part"); mpn = {}
cparty = {"Conservative": "Conservative Party of Canada", "Liberal": "Liberal Party of Canada", "NDP": "New Democratic Party", "Bloc Québécois": "Bloc Québécois", "Green Party": "Green Party of Canada"}
for m in ET.parse(RAW / "ca_mps.xml").getroot():
    g = m.findtext; n = f"{g('PersonOfficialFirstName')} {g('PersonOfficialLastName')}"; i = mpn[g("PersonId")] = node("mp:" + g("PersonId"), n, POL, f"{g('CaucusShortName')}, MP", g("ConstituencyName")); nodes[i]["x"]["party"] = "C" + g("CaucusShortName")[:1]; link(i, COM_, "office"); cite(i, COM_, "office", 1, "x", "Official list of members", "https://www.ourcommons.ca/Members/en/search"); q = cparty.get(g("CaucusShortName"))
    if q: link(i, node("cp:" + q, q, PAC, "Party", "Canada"), "office")
for m in ET.parse(RAW / "ca_ministers.xml").getroot():
    g = m.findtext; i = mpn.get(g("PersonId")) or node("mp:" + g("PersonId"), f"{g('PersonOfficialFirstName')} {g('PersonOfficialLastName')}", POL, "Minister", "Canada"); nodes[i]["s"] = nodes[i]["s"].split(",")[0] + ", " + g("Title"); link(i, PMC, "office")
raised = DD(C); ndon = DD(C)
with zipfile.ZipFile(RAW / "ca_gifts.zip") as z:
    for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8-sig", errors="replace")):
        if r[0].startswith("Registered part") and r[9][:2] == "20": p_ = r[2]; y = int(r[9][:4]); a = f0(r[23].strip()) + f0(r[24].strip()); raised[p_][y] += a; ndon[p_][y] += 1
say("Canadian parties", {k: dict(sorted(v.items())[-3:]) for k, v in sorted(raised.items(), key=lambda q: -sum(q[1].values()))[:6]})
def cparty_of(n):
    k = plain(n)
    for a, b in (("CONSERVATIVE", "Conservative Party of Canada"), ("LIBERAL", "Liberal Party of Canada"), ("NEW DEMOCRATIC", "New Democratic Party"), ("BLOC", "Bloc Québécois"), ("GREEN", "Green Party of Canada"), ("PEOPLES PARTY", "People's Party of Canada")):
        if k.startswith(a): return b
for n, v in raised.items():
    q = cparty_of(n)
    if q: x = nodes[node("cp:" + q, q, PAC, "Party", "Canada")]["x"]; h = dict(x.get("raised", [])); [h.__setitem__(y, h.get(y, 0) + round(a)) for y, a in v.items() if y >= 2010]; x["raised"] = sorted(h.items())
say("after Canada", len(nodes), len(edges))

# ================= United Kingdom =================
UKG = node("uk", "UK government", GOV, "Government", "United Kingdom"); UKC, UKL = node("uk:c", "UK House of Commons", GOV, "Parliament", "United Kingdom"), node("uk:l", "House of Lords", GOV, "Parliament", "United Kingdom"); link(UKC, UKG, "part"); link(UKL, UKG, "part"); mp = {}; upn = {}
def ukparty(n):
    n = re.sub(r"\s*\(.*?\)|\s+Party$| and Unionist Party$", "", n).strip(); n = {"Labour": "Labour", "Conservative and Unionist": "Conservative"}.get(n, n); return node("up:" + n, n + (" Party (UK)" if n in ("Labour", "Conservative", "Green") else ""), PAC, "Party", "United Kingdom")
for h, i_, n, p_, w, sx in J("uk_members.json"):
    if h == 2: continue
    i = node(f"um:{i_}", n, POL, f"{p_}, MP", w or "United Kingdom"); nodes[i]["x"]["party"] = "U" + p_[:1]; mp[i_] = i; upn[who(n)] = i; nodes[i]["x"]["sex"] = sx; link(i, UKC, "office"); cite(i, UKC, "office", 1, "x", "Official member page", f"https://members.parliament.uk/member/{i_}/contact")
    if p_ and p_ != "Independent": link(i, ukparty(p_), "office")
for q in J("uk_posts.json"):
    q = q.get("value", q)
    for h in q.get("postHolders", []):
        m = h["member"]["value"]; i = mp.get(m["id"]) or node(f"um:{m['id']}", m["nameDisplayAs"], POL, f"{(m.get('latestParty') or {}).get('name', '')}, Lords", "United Kingdom"); nodes[i]["s"] = nodes[i]["s"].split(",")[0] + ", " + q["name"]; link(i, UKG, "office")
ug = DD(float); un = {}; ur, uh = DD(list), DD(C)
pound = lambda s: float(s.replace("£", "").replace(",", "") or 0)
UKOLD = list(csv.DictReader(io.TextIOWrapper(gzip.open(PAST / "uk_gifts.csv.gz"), "utf-8-sig"))) if (PAST / "uk_gifts.csv.gz").exists() else []
for old_, r in [*((0, r) for r in rd("uk_gifts.csv")), *((1, r) for r in UKOLD)]:
    if r["DonorStatus"] == "Public Fund" or not r["DonorName"].strip(): continue
    ind = r["DonorStatus"] == "Individual"; d = ("p", who(r["DonorName"])) if ind else ("o", key(r["DonorName"])); k_ = (d, r["RegulatedEntityName"].strip(), r["RegulatedEntityType"]); uh[k_][r["AcceptedDate"][-4:]] += pound(r["Value"]); ur[k_].append((pound(r["Value"]), r["ECRef"], r["AcceptedDate"])); old_ or ug.__setitem__(k_, ug[k_] + pound(r["Value"])); un.setdefault(d, (re.sub(r"\s+", " ", re.sub(r"^(Mr|Mrs|Ms|Dr|Sir|Prof)\s+", "", r["DonorName"].strip())), r["DonorStatus"]))
utot = C()
for (d, e, t), v in ug.items(): utot[d] += v
def ukedge(d, e, t):
    if t == "Political Party": b = ukparty(e)
    else: b = upn.get(who(e)) if t in ("Regulated Donee", "MP - Member of Parliament") else None
    if b is None: b = node("ur:" + e, e, PAC, "Campaign group" if "Third" in t or "Referendum" in t else "Politician or group", "United Kingdom")
    n, st = un[d]
    if d[0] == "p": a = node("ud:" + d[1], n, PER, "Political donor", "United Kingdom")
    else: a = byname.get(d[1]); a = a if a is not None and nodes[a]["p"] in ("United Kingdom", "") else node("uo:" + d[1], n, UNI if st == "Trade Union" else CO, "Union" if st == "Trade Union" else st, "United Kingdom")
    return a, b
for (d, e, t), h_ in uh.items():
    v = ug.get((d, e, t), 0); now_ = utot[d] >= 5e4 and v >= 1e4
    if not now_ and sum(h_.values()) < 1e5: continue
    a, b = ukedge(d, e, t); [when(a, b, "uk_gift", y, q) for y, q in h_.items()]; [cite(a, b, "uk_gift", *q[:1], "k", q[1], q[2], round(q[0])) for q in sorted(ur[(d, e, t)], reverse=True)[:3]]
    if now_: nodes[a]["x"]["ukgiven"] = round(utot[d]); link(a, b, "uk_gift", v)
say("after UK", len(nodes), len(edges))

# ================= intelligence agencies and heads of state =================
# Wikidata still lists spy chiefs who left years ago, so these were read off the agencies' own pages on 30 December 2026. Check them again when one changes.
SPY = [("Office of the Director of National Intelligence", US, "Jay Clayton", "Director since August 2026", "https://www.odni.gov/leadership/"), ("Central Intelligence Agency", US, "John Ratcliffe", "Director since January 2025", "https://www.cia.gov/about/director-of-cia/"), ("National Security Agency", US, "Joshua Rudd", "Director since March 2026", "https://www.nsa.gov/About/Leadership/"), ("National Reconnaissance Office", US, "Roger Mason", "Director since August 2026", "https://www.nro.gov/About-NRO/Leadership/leadership-mason/"), ("National Geospatial-Intelligence Agency", US, "Michele Bredenkamp", "Director since November 2025", "https://www.nga.mil/about/Lieutenant_General_Michele_Bredenkamp_Director.html"), ("Defense Intelligence Agency", US, "James Adams", "Director", "https://www.dia.mil/News-Features/Articles/Article-View/Article/4411953/"), ("Federal Bureau of Investigation", US, "Kash Patel", "Director", "https://www.fbi.gov/about/leadership-and-structure"), ("Canadian Security Intelligence Service", CA, "Daniel Rogers", "Director", "https://www.canada.ca/en/security-intelligence-service/corporate/director.html"), ("Communications Security Establishment", CA, "Caroline Xavier", "Chief since August 2022. Scott Jones was named to succeed her in September 2026", "https://www.cse-cst.gc.ca/en/corporate-information/caroline-xavier"), ("MI5", UKG, "Ken McCallum", "Director General since April 2020", "https://www.gov.uk/government/people/ken-mccallum"), ("Secret Intelligence Service", UKG, "Blaise Metreweli", "Chief since October 2025", "https://www.gov.uk/government/news/first-ever-female-mi6-chief-appointed"), ("Government Communications Headquarters", UKG, "Anne Keast-Butler", "Director since 2023", "https://www.gchq.gov.uk")]
for a, c, n, t, u in SPY: i = node("s:" + a, a + (" (MI6)" if a.startswith("Secret I") else ""), INT, "Intelligence agency", nodes[c]["p"] or "US"); link(i, c, "part"); team[i].append([n, t, 0, "web:" + u]); link(node("sp:" + n, n, PER, "Head of " + a, nodes[c]["p"]), i, "runs"); cite(at["sp:" + n], i, "runs", 1, "x", "Its own leadership page", u)
HANDSPY = {a for a, *_ in SPY} | {"MI6", "GCHQ", "Security Service", "Communications Security Establishment Canada", "United States Intelligence Community", "National Security Council", "United States National Security Council"}
WD = (RAW / "wd_intel.json").exists() and (RAW / "wd_heads.json").exists()
if WD:
    W = J("wd_intel.json"); isq = lambda s: re.fullmatch(r"Q\d+", s); land = {}
    def country(q, n): return {"United States": US, "Canada": CA, "United Kingdom": UKG}.get(n) if n in ("United States", "Canada", "United Kingdom") else node("n:" + q, n, NAT, "Country", "")
    for r in W["a"]:
        if r["aLabel"] in HANDSPY: continue
        if not isq(r["aLabel"]) and not isq(r["cLabel"]): i = node("i:" + r["a"], r["aLabel"], INT, "Intelligence agency", r["cLabel"]); link(i, country(r["c"], r["cLabel"]), "part")
    newest = {}
    for r in W["h"]:
        if not isq(r["pLabel"]) and "i:" + r["a"] in at and r.get("from", "")[:4].isdigit() and int(r["from"][:4]) >= time.gmtime().tm_year - 5 and (r["a"] not in newest or r.get("from", "") > newest[r["a"]].get("from", "")): newest[r["a"]] = r
    for a, r in newest.items(): i = at["i:" + a]; team[i].append([r["pLabel"], "Head" + (f", since {r['from'][:4]}" if r.get("from") else ""), 0, "wd:" + r["p"]]); link(node("w:" + r["p"], r["pLabel"], PER, "Head of " + nodes[i]["n"], nodes[i]["p"]), i, "runs"); cite(at["w:" + r["p"]], i, "runs", 1, "x", "Wikidata", "https://www.wikidata.org/wiki/" + a)
    seen_ = {}
    for r in J("wd_heads.json"):
        if not isq(r["pLabel"]) and r["cLabel"] not in ("United States", "Canada", "United Kingdom") and r.get("from", "") >= seen_.get((r["c"], r["role"]), ("",))[0]: seen_[(r["c"], r["role"])] = (r.get("from", ""), r)
    for (c, role), (_, r) in seen_.items(): i = node("w:" + r["p"], r["pLabel"], POL, role.capitalize(), r["cLabel"]); link(i, country(c, r["cLabel"]), "office"); cite(i, country(c, r["cLabel"]), "office", 1, "x", "Wikidata", "https://www.wikidata.org/wiki/" + c); team[at["n:" + c]].append([r["pLabel"], role.capitalize() + (f", since {r['from'][:4]}" if r.get("from") else ""), 0, "wd:" + r["p"]])
say("after agencies", len(nodes), len(edges), "wikidata", WD)

# ================= who runs the departments, and the laws that paid for them =================
CABINET = {"Department of State": "Marco Rubio", "Department of the Treasury": "Scott Bessent", "Department of Defense": "Pete Hegseth", "Department of Justice": "Todd Blanche", "Department of the Interior": "Doug Burgum", "Department of Agriculture": "Brooke Rollins", "Department of Commerce": "Howard Lutnick", "Department of Labor": "Keith Sonderling", "Department of Health and Human Services": "Robert F. Kennedy Jr.", "Department of Housing and Urban Development": "Scott Turner", "Department of Transportation": "Sean Duffy", "Department of Energy": "Chris Wright", "Department of Education": "Linda McMahon", "Department of Veterans Affairs": "Doug Collins", "Department of Homeland Security": "Markwayne Mullin"}      # read on 30 December 2026
OUTGO = {a[0]: a[3] for a in S["agencies"]}
for d, n in CABINET.items():
    if "g:" + d in at:
        t = "Attorney General" if d.endswith("Justice") else "Secretary"; i = at["g:" + d]; q = node("cab:" + n, n, POL, t + (", " + d.replace("Department of the ", "").replace("Department of ", "") if t == "Secretary" else ""), "US"); link(q, i, "runs"); cite(q, i, "runs", 1, "x", "List of the US cabinet, Wikipedia", "https://en.wikipedia.org/wiki/Cabinet_of_the_United_States"); team[i].insert(0, [n, t, 0, "web:https://en.wikipedia.org/wiki/Cabinet_of_the_United_States"]); nodes[q]["x"]["ctrl"] = round(OUTGO.get(d, 0))
for a, v in OUTGO.items():
    if "g:" + a in at: nodes[at["g:" + a]]["x"]["out"] = round(v)
V = J("us_votes.json"); PAID = [["Department of Defense", "Department of Health and Human Services", "Department of Labor", "Department of Education", "Department of Transportation", "Department of Housing and Urban Development", "Department of the Treasury", "Department of State", "General Services Administration"], ["Department of Commerce", "Department of Justice", "National Aeronautics and Space Administration", "National Science Foundation", "Department of Energy", "Department of the Interior", "Environmental Protection Agency"], ["Department of Agriculture", "Department of Veterans Affairs"], sorted({a for (a, k), y in YEAR.items() if y < FY and k == "grant"} & {"Department of Health and Human Services", "Department of Commerce", "Department of Energy", "Department of Justice", "Department of the Interior", "Environmental Protection Agency"})]
for l, ds in zip(V, PAID):
    i = node("law:" + l["n"], l["n"], LAW, "Law setting agency budgets" + (f", Public Law {l['pl']}" if l["pl"] else ""), "US"); T = {}
    for ch in ("senate", "house"):
        for w_ in ("Yea", "Nay"): T[ch[0] + w_[0]] = sorted((n for c, n in l[ch].values() if c in (w_, {"Yea": "Aye", "Nay": "No"}[w_])))
        for b, (c, n) in l[ch].items():
            if "b:" + b in at and c in ("Yea", "Aye", "Nay", "No"): link(at["b:" + b], i, "yes" if c in ("Yea", "Aye") else "no"); cite(at["b:" + b], i, "yes" if c in ("Yea", "Aye") else "no", 1, "x", f"{ch.capitalize()} roll call, {l[ch[0] + 'd'].split(',  ')[0]}", l[ch[0] + "u"])
    nodes[i]["x"].update({"votes": T, "su": l["su"], "hu": l["hu"], "sd": l["sd"].split(",  ")[0], "hd": l["hd"], "bill": l["bill"]})
    for d in ds:
        if "g:" + d in at: link(i, at["g:" + d], "law"); cite(i, at["g:" + d], "law", 1, "x", f"{l['bill']}, Senate vote", l["su"]); cite(i, at["g:" + d], "law", 0, "x", f"{l['bill']}, House vote", l["hu"])

# ================= foreign money and foreign agents =================
SAME = {"KOREA SOUTH": "South Korea", "ENGLAND": "United Kingdom", "SCOTLAND": "United Kingdom", "WALES": "United Kingdom", "NORTHERN IRELAND": "United Kingdom", "GREAT BRITAIN": "United Kingdom", "TURKEY": "Turkey", "TURKIYE": "Turkey", "PEOPLES REPUBLIC OF CHINA": "China", "THE NETHERLANDS": "Netherlands", "KINGDOM OF THE NETHERLANDS": "Netherlands", "RUSSIAN FEDERATION": "Russia", "COTE DIVOIRE": "Ivory Coast", "CONGO DEMOCRATIC REPUBLIC OF THE": "DR Congo", "CONGO DEMOCRATIC REPUBLIC": "DR Congo", "DEMOCRATIC REPUBLIC OF THE CONGO": "DR Congo", "VIET NAM": "Vietnam", "EGYPT ARAB REPUBLIC OF": "Egypt", "YEMEN REPUBLIC OF": "Yemen", "KYRGYZ REPUBLIC": "Kyrgyzstan", "LAO PEOPLES DEMOCRATIC REPUBLIC": "Laos", "REPUBLIC OF IRELAND": "Ireland", "THE BAHAMAS": "Bahamas", "THE GAMBIA": "Gambia", "GAMBIA THE": "Gambia", "SLOVAK REPUBLIC": "Slovakia", "CZECH REPUBLIC": "Czechia", "HONG KONG SAR CHINA": "Hong Kong", "TAIWAN CHINA": "Taiwan", "VENEZUELA REPUBLICA BOLIVARIANA DE": "Venezuela", "IRAN ISLAMIC REPUBLIC OF": "Iran", "BOSNIA HERZEGOVINA": "Bosnia and Herzegovina"}
CN = {plain(d["n"]): i for i, d in enumerate(nodes) if d["k"] == NAT}
def land(n):
    k = plain(n); m = SAME.get(k) or nice(str(n).upper()); k = plain(m)
    if k not in CN: CN[k] = node("land:" + k, m, NAT, "Country", "")
    return CN[k]
import openpyxl
UNI_ = {}; pre = re.compile(r"^(THE )?(BOARD OF )?(TRUSTEES|REGENTS|PRESIDENT AND FELLOWS|PRESIDENT FELLOWS|GOVERNING COUNCIL|CORPORATION) OF (THE )?")
for i, d in enumerate(nodes):
    if d["k"] in (NP, GOV) and re.search(r"(?i)universit|college|institute|school", d["n"]): UNI_.setdefault((pre.sub("", plain(d["n"])), d["p"]), i)
ODD = {"HARVARD UNIVERSITY": "HARVARD COLLEGE", "STANFORD UNIVERSITY": "LELAND STANFORD JUNIOR UNIVERSITY", "YALE UNIVERSITY": "YALE UNIVERSITY"}; ub = openpyxl.load_workbook(RAW / "us_universities.xlsx", read_only=True).worksheets[0]; uyy, uyr = DD(C), DD(list); uy, uo, UD = C(), C(), (RAW / "us_universities.txt").read_text()
for r in ub.iter_rows(min_row=4, values_only=True):
    if isinstance(r[4], (int, float)) and r[6]: k_ = (r[1] or "Unnamed school", r[3] or "", r[6]); uy[k_] += r[4]; d_ = r[16] or r[17]; y_ = getattr(d_, "year", 0); uyy[k_][y_] += r[4]; uyr[k_].append((r[4], str(d_)[:10] if d_ else "", r[5] or "", r[7] or r[8] or ""))
for (u, st, c), v in uy.items(): uo[(u, st)] += v
UN = {}
for (u, st, c), v in uy.items():
    if v < 1e6: continue
    if (u, st) not in UN: k = ODD.get(plain(u), plain(u)); i = UNI_.get((k, st)); UN[(u, st)] = i if i is not None else node("sc:" + k + st, u, NP, "University", st); nodes[UN[(u, st)]]["x"]["foreign"] = round(uo[(u, st)])
    link(land(c), UN[(u, st)], "uni", v); [when(land(c), UN[(u, st)], "uni", y, q) for y, q in uyy[(u, st, c)].items()]; [cite(land(c), UN[(u, st)], "uni", q[0], "g", q[1], q[2], q[3][:80], round(q[0])) for q in sorted(uyr[(u, st, c)], key=lambda q: -q[0])[:3]]
say("universities", len(UN), "from abroad", round(sum(uy.values()) / 1e9, 1), "billion")
ZR = lambda f: csv.DictReader(io.TextIOWrapper((z := zipfile.ZipFile(RAW / f)).open(z.namelist()[0]), "latin1")); active = C(); FIRM = {}
for r in ZR("fara_ForeignPrincipals.zip"):
    end_ = r["Foreign Principal Termination Date"][-4:] if r["Foreign Principal Termination Date"] else ""; beg_ = r["Foreign Principal Registration Date"][-4:]; beg_ = beg_ if beg_.isdigit() else ""
    if end_ and (not end_.isdigit() or int(end_) < Y0): continue
    p_, c, f = r["Foreign Principal"].strip(), r["Country/Location Represented"], r["Registrant Name"].strip()
    if not p_ or not f: continue
    j = byname.get(key(f)); j = j if j is not None else next((i for i in [at.get("l:" + key(f))] if i is not None), None); j = j if j is not None else node("fa:" + key(f), nice(f), LOB, "Registered foreign agent", "US"); FIRM[r["Registration Number"]] = j
    gv = re.search(r"(?i)embassy|ministry|government|republic|kingdom|state of|office of|council|consulate|sultanate|emirate|president|parliament|commission|authority|agency|department|party", p_); i = node("fp:" + plain(p_), nice(p_), GOV if gv else CO, "Client of a registered foreign agent", ""); q = land(c); nodes[i]["p"] = nodes[q]["n"]; [when(i, j, "agent", y, 1) for y in range(max(Y0, int(beg_ or Y0)), int(end_ or Y1) + 1)]; cite(i, j, "agent", 1, "f", r["Registration Number"], r["Foreign Principal Registration Date"], r["Foreign Principal Termination Date"]); link(i, q, "from"); cite(i, q, "from", 1, "f", r["Registration Number"], r["Foreign Principal Registration Date"], "")
    if end_: continue
    link(i, j, "agent"); active[nodes[q]["n"]] += 1; nodes[j]["x"]["fara"] = r["Registration Number"]
docs = DD(list)
for r in ZR("fara_RegistrantDocs.zip"):
    if r["Document Type"] in ("Informational Materials", "Exhibit AB") and r["Registration Number"] in FIRM: docs[FIRM[r["Registration Number"]]].append([r["Date Stamped"], r["Document Type"], (r["Foreign Principal Name"] or "").strip()[:90], r["URL"]])
for i, l in docs.items(): l.sort(key=lambda q: (q[0][6:], q[0][:5]), reverse=True); nodes[i]["x"]["docs"] = [q for q in l if q[1][0] == "E"][:3] + [q for q in l if q[1][0] == "I"][:5]
say("foreign agents", len(set(FIRM.values())), "clients", sum(active.values()), active.most_common(5))

# ================= World Bank contracts, and lobbying in Brussels =================
WBN = node("wb", "World Bank", GOV, "International lender", ""); wgy, wgr = DD(C), DD(list); wg = DD(list); ws, wc, wp = C(), C(), {}
for x in J("worldbank.json"): wg[x[5]].append(x)
for l in wg.values():
    share = len(l) if len({y[3] for y in l}) == 1 else 1       # partners on one contract are each listed at its full value
    for bc, sn, sc, v, fy_, no_, _i, pj in l:
        if sn and v and bc: k = key(sn); wgy[(bc, k)][fy_] += v / share; wgr[(bc, k)].append((v / share, no_, fy_, (pj or "")[:90])); ws[k] += v / share; wc[(bc, k)] += v / share; wp.setdefault(k, (sn, sc or ""))
for (bc, k), v in wc.items():
    if ws[k] >= 2e7 and v >= 5e6 and len(k) > 3 and not re.search(r"^(INDIVIDUAL|VARIOUS|JOINT VENTURE|CONSORTIUM)", k):
        i = byname.get(k); i = i if i is not None else org(wp[k][0], GOV if "UNITED NATIONS" in k or "WORLD FOOD" in k or "ORGANIZATION" in k else CO, "World Bank contractor", wp[k][1])
        if i is not None: link(land(bc), i, "wb", v); [when(land(bc), i, "wb", y, q) for y, q in wgy[(bc, k)].items()]; [cite(land(bc), i, "wb", q[0], "w", q[1], q[2], q[3], round(q[0])) for q in sorted(wgr[(bc, k)], key=lambda q: -q[0])[:3]]
bt = C()
for (bc, k), v in wc.items(): bt[bc] += v
for bc, v in bt.items():
    if v >= 5e7: link(WBN, land(bc), "lend", v); cite(WBN, land(bc), "lend", v, "w", "", "", "All its contracts since 2020, added up", round(v)); bty = C(); [bty.update(wgy[q]) for q in wgy if q[0] == bc]; [when(WBN, land(bc), "lend", y, q) for y, q in bty.items()]
EUI = node("eu", "European Union institutions", GOV, "Government", "European Union"); en = 0
EUX = re.sub(r"&#(x[0-9a-fA-F]+|\d+);", " ", (RAW / "eu_register.xml").read_text("utf8", "replace"))      # the file carries control characters no parser accepts
for e in (ET.fromstring(m[0]) for m in re.finditer(r"<interestRepresentative>.*?</interestRepresentative>", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", EUX), re.S)):
    c = e.find("financialData/closedYear/costs"); v = 0
    if c is not None: v = float(c.findtext("absoluteCost") or c.findtext("range/min") or 0)
    n = e.findtext("name/originalName") or ""; ct = e.findtext("registrationCategory") or ""; co = e.findtext("headOffice/country") or ""
    if v >= 5e5 and n:
        i = byname.get(key(n)); i = i if i is not None else org(n, UNI if re.search(r"(?i)union|association", ct) else LOB if re.search(r"(?i)consultanc|law firm", ct) else CO if re.search(r"(?i)compan", ct) else NP, ct[:60] or "EU lobbyist", nice(co))
        if i is not None: link(i, EUI, "eulobby", v); cite(i, EUI, "eulobby", v, "e", e.findtext("identificationCode") or "", (e.findtext("financialData/closedYear/endDate") or "")[:10], round(v)); when(i, EUI, "eulobby", (e.findtext("financialData/closedYear/endDate") or "")[:4], v); nodes[i]["x"]["eul"] = round(v); en += 1
del EUX; wn = len(ws); wg.clear(); wgr.clear(); wgy.clear(); wc.clear(); wp.clear(); ws.clear()
say("World Bank", wn if wn else len(ws), "suppliers; EU lobbyists over half a million", en)

# ================= shares bought and sold by House members =================
dist = {m.findtext("statedistrict"): m.find("member-info") for m in hx.iter("member") if m.find("member-info") is not None}; mt = DD(list); buyers = DD(set); TR = J("us_trades.json"); ntr = 0
TRK, TS, TRF = {}, C(), DD(list)
def trade(i, tk, nm_, t, d, lo, own, doc):
    global ntr
    mt[i].append([d, "Bought" if t == "P" else "Sold", nm_[:60], lo, own, doc]); ntr += 1; k = tk or key(nm_); TRK.setdefault(k, nm_); buyers[(k, t)].add(i); TS[(i, k, t)] += lo; TRF[(i, k, t)].append((lo, d, doc))
for doc, x in TR.items():
    m = dist.get(x["st"]) if x["st"] in dist else dist.get(x["st"][:2] + "00")
    if m is None or plain(m.findtext("lastname"))[:5] != plain(x["n"].split(" ", 1)[-1] if len(x["n"].split()) == 2 else x["n"].split()[-1])[:5] and plain(m.findtext("lastname")) not in plain(x["n"]): continue
    i = at.get("b:" + m.findtext("bioguideID"))
    if i is None: continue
    for a, t, d, lo, own in x["t"]:
        if "[ST]" not in a and "[OP]" not in a: continue
        tk = (re.findall(r"\(([A-Z][A-Z.\-]{0,5})\)", a) or [""])[-1]; nm_ = re.sub(r"\s*\((?:[A-Z][A-Z.\-]{0,5})\).*$|\s*\[(ST|OP)\].*$", "", a); nm_ = re.sub(r"(?i)\s*[-,]?\s*(class [a-c]|series [a-c]|common|ordinary|capital|american depositary|depositary|sponsored|adr|ads|new york registry|registry)\b.*$", "", nm_).strip(" -,.")
        if len(nm_) < 2 or t == "E": continue
        trade(i, tk, nm_, t, d, lo, own, f"{x['y']}/{doc}")
sen = {who(d["n"]): i for i, d in enumerate(nodes) if d["s"].endswith(", senator")}; sl = C(who(d["n"]).split()[-1] for d in nodes if d["s"].endswith(", senator"))
for doc, x in (J("us_senate_trades.json") if (RAW / "us_senate_trades.json").exists() else {}).items():
    w = who(x["n"]); i = sen.get(w); i = i if i is not None else next((v for k, v in sen.items() if k.split()[-1] == w.split()[-1] and sl[w.split()[-1]] == 1), None)
    if i is None: continue
    for a, tk, ty, t, d, lo, own in x["t"]:
        if ty not in ("Stock", "Stock Option") or t[0] not in "PS": continue
        nm_ = re.sub(r"(?i)\s*[-,]?\s*(class [a-c]|series [a-c]|common|ordinary|capital|american depositary|depositary|sponsored|adr|ads|option type)\b.*$", "", a).strip(" -,."); trade(i, re.sub(r"[^A-Z.]", "", tk), nm_, t[0], d, lo, {"Spouse": "SP", "Joint": "JT", "Child": "DC"}.get(own, ""), "s:" + doc)
for (i, k, t), v in TS.items():
    c = org(TRK[k], CO, "Listed company", "")
    if c is not None: y_ = "buy" if t == "P" else "sell"; link(i, c, y_, v); [when(i, c, y_, q[1][-4:], q[0]) for q in TRF[(i, k, t)]]; [cite(i, c, y_, q[0], "t", q[2], q[1], q[0]) for q in sorted(TRF[(i, k, t)], reverse=True)[:4]]
for (k, t), l in buyers.items():
    c = org(TRK[k], CO, make=False)
    if c is not None: q = nodes[c]["x"].setdefault("trad", [0, 0]); q[t != "P"] += len(l)
for i, l in mt.items(): l.sort(key=lambda q: (q[0][6:], q[0][:5]), reverse=True); nodes[i]["x"]["trades"] = l[:60]; nodes[i]["x"]["ntr"] = len(l); nodes[i]["x"]["tv"] = sum(q[3] for q in l)
say("share trades", ntr, "by", len(mt), "members")

# ================= big funds and listed companies, when the SEC files are there =================
if (RAW / "sec_holdings.json").exists():
    # the reports write names their own way: DISNEY WALT CO, COMCAST CORP NEW, BANK OF AMERICA CORP /DE/
    FIX = {"DISNEY WALT": "Walt Disney", "NEW YORK TIMES": "The New York Times Company", "GENERAL DYNAMICS": "General Dynamics", "LILLY ELI": "Eli Lilly", "SCHWAB CHARLES": "Charles Schwab", "DEERE": "John Deere", "PARAMOUNT SKYDANCE": "Paramount Skydance", "BLACKROCK": "BlackRock", "FMR": "Fidelity (FMR)", "STATE STREET": "State Street"}
    def sec_name(n):
        n = re.sub(r"\s*/[A-Z]{2,3}/?\s*$", "", n.strip()); n = re.sub(r"(?i)\s+(MTN BE|NEW|DEL|COM|CL [A-C]|ORD|SHS|N Y|I?N?C? ?DEL)$", "", n)
        if re.match(r"(?i)vanguard (group|capital|portfolio|global|fiduciary)", n): return "Vanguard"
        return FIX.get(key(n), n)
    FUNDS = re.compile(r"(?i)\b(ishares|spdr|etf|etfs|index f|vanguard (index|scottsdale|bd|intl|star|world|whitehall|specialized|tax|mun|malvern|admiral)|invesco (qqq|exch)|proshares|select sector|fds|funds?|trust ser|schwab strategic|first tr|wisdomtree|vaneck|global x|j ?p ?morgan exchange|dimensional|ssga|tr(ust)?$)\b")
    MEDIA = re.compile(r"(?i)^(walt disney|fox corp|news corp|comcast|the new york times|warner bros|paramount|netflix|alphabet|meta platforms|nexstar|sinclair|gray media|tegna|gannett|usa today|lee enter|scripps|iheart|siriusxm|sirius xm|spotify|reddit|snap|pinterest|charter comm|rumble|trump media|omnicom|thomson reuters|nielsen|liberty media|versant)\b")
    H13, ft, ic, HV = J("sec_holdings.json"), C(), C(), {}
    for f, acc, n, c, v in H13["rows"]:
        if FUNDS.search(n): continue
        f, n = sec_name(f), sec_name(n); ft[f] += v; ic[n] += v; q = HV.setdefault((f, n), [0, acc, 0]); q[0] += v
        if v > q[2]: q[1], q[2] = acc, v
    for (f, n), (v, acc, _) in HV.items():
        near = MEDIA.match(n) or (byname.get(key(n)) is not None and nodes[byname[key(n)]].get("s") == "Arms maker")
        if not near and (ft[f] < 5e10 or v < 1e9): continue
        a = org(f, CO, "Fund manager"); b = org(n, CO, "Listed company", "", bool(near) or ic[n] >= 5e9)
        if a is None or b is None or a == b: continue
        link(a, b, "holds", v); cite(a, b, "holds", v, "x", f"Quarterly holdings report, {H13['period']}", f"https://www.sec.gov/Archives/edgar/data/{int(acc[:10])}/{acc.replace('-', '')}/"); nodes[a]["x"]["fund"] = round(ft[f])
if (RAW / "sec_insiders.json").exists():
    for k, l in J("sec_insiders.json").items():
        n, cik = k.rsplit("|", 1); i = byname.get(key(n))
        if i is None or nodes[i]["k"] != CO or team.get(i): continue
        flip = lambda q: person(re.sub(r"^(\S+)\s+(.+)$", r"\2 \1", q) if "," not in q else q)
        team[i] = [[flip(q[0]), nice(q[1].upper())[:70] + " (filed " + q[2][3:6].title() + " " + q[2][-4:] + ")", 0, f"web:https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=4"] for q in sorted(l, key=lambda q: (not re.search(r"(?i)chief exec|\bceo\b", q[1]), not re.search(r"(?i)chief|president|chair", q[1])))[:25] if not NOTAPERSON.search(q[0])]
say("fund holdings", sum(t == TX["holds"] for _, _, t in edges))

# ================= lobbying =================
lob = {}; LB = J("us_lobby.json") if (RAW / "us_lobby.json").exists() else {}; LY = None; seenf = set(); BLANK = re.compile(r"(?i)^\W*(n/?a|none|no|not applicable|null)?\W*$"); hire = DD(C); own_, issues, doors, lobn = C(), DD(C), DD(dict), DD(set); bodies = DD(C); latest = {}
for q, fs in LB.items():
    for f in fs:
        k = key(f["cl"]); i = byname.get(k)
        if i is None or f["url"] in seenf: continue
        seenf.add(f["url"]); LY = max(LY or "", f["at"][:4])
        for n, pos in f["l"]:
            n = person(n); lobn[i].add(n)
            if pos and not BLANK.match(pos): doors[i].setdefault(n, [re.sub(r"\s+", " ", pos).strip()[:220], nice(f["reg"]), f["url"]])
        for s in f["i"]: issues[i][s] += 1
        for g in f["g"]: bodies[i][g] += 1
        if f["in"] is None and f["ex"] is None: continue
        a = (i, key(f["reg"]), f["per"])
        if a not in latest or f["at"] > latest[a]["at"]: latest[a] = f
for (i, rk, per), f in latest.items():
    if f["ex"] is not None and rk == key(f["cl"]): own_[i] += float(f["ex"])
    elif f["in"] is not None: hire[i][nice(f["reg"])] += float(f["in"])
for i in set(own_) | set(hire):
    x = nodes[i]["x"]; x["lobby"] = round(own_[i] or sum(hire[i].values())); x["door"] = len(doors[i]); x["lobn"] = len(lobn[i])
    for f, v in hire[i].items():
        if v >= 1e4: j = byname.get(key(f)); j = j if j is not None and nodes[j]["k"] == LOB else node("l:" + key(f), f, LOB, "Lobbying firm", "US"); link(i, j, "lobby", v); when(i, j, "lobby", LY, v); [cite(i, j, "lobby", float(q["in"] or 0), "l", q["url"], q["per"].replace("_", " "), round(float(q["in"] or 0))) for (a_, _r, _p), q in latest.items() if a_ == i and nice(q["reg"]) == f]
say("lobbying", len(LB), "searched", sum("lobby" in d["x"] for d in nodes), "matched, year", LY)

# ================= pack =================
known = {(who(nodes[a]["n"]), b): a for (a, b, ty) in edges if ty == TX["runs"] and nodes[a]["k"] == PER}
for i, l in list(team.items()):                # leaders of the biggest organisations become points of their own
    x = nodes[i]["x"]
    if not l or not (x.get("rev", 0) >= 5e8 or x.get("ast", 0) >= 5e9 or x.get("gave", 0) >= 1e8 or l[0][3][:3] == "usa" and spent[(i, "contract")] >= 3e8): continue
    for n, t, pay, src in l[:1] if l[0][3][:3] == "irs" else l[:5]:
        w = who(n); j = known.get((w, i)); j = j if j is not None else node(f"t:{nodes[i]['id']}:{w}", n, PER, t, nodes[i]["n"]); link(j, i, "runs"); cite(j, i, "runs", 1, *(("n", nodes[i]["x"].get("ein", ""), nodes[i]["x"].get("end", ""), 0) if src[:3] == "irs" else ("x", "Contract that lists its executives", "https://www.usaspending.gov/award/" + src[4:]) if src[:4] == "usa:" else ("x", "Source page", src[4:]) if src[:4] == "web:" else ("x", "Source", ""))) if (j, i, TX["runs"]) not in CITE else None
        if x.get("gave", 0) >= 1e8: nodes[j]["x"]["ctrl"] = max(x["gave"], nodes[j]["x"].get("ctrl", 0))
        if pay: nodes[j]["x"]["pay"] = max(round(pay), nodes[j]["x"].get("pay", 0))
for (a, b, t), h_ in YRS_.items():
    if (a, b, t) not in edges: edges[(a, b, t)] = [0, 0]
E = [(a, b, t, max(0, round(v)), n) for (a, b, t), (v, n) in edges.items() if v > 0 or not TYPES[t][1] or (a, b, t) in YRS_]
deg = C(); [deg.update((a, b)) for a, b, *_ in E]; live = [i for i, d in enumerate(nodes) if deg[i] or d["k"] == INT]
W8 = {t: np.percentile([v for *_, q, v, _ in E if q == t and v > 0] or [1], 99.5) for t in range(len(TYPES))}
SOFT = {TX["buy"]: .12, TX["sell"]: .12, TX["wb"]: .7, TX["eulobby"]: .5, TX["uni"]: .8, TX["holds"]: .3}
def heft(e): return (.002 if TYPES[e[2]][0] in ("yes", "no") else .02) if not TYPES[e[2]][1] else min(1.5, e[3] / W8[e[2]]) * SOFT.get(e[2], 1)
size = C()
for e in E: h = heft(e); size[e[0]] += h; size[e[1]] += h
live.sort(key=lambda i: -size[i]); new = {i: k for k, i in enumerate(live)}; ORIG = {(new[a], new[b], t): (a, b, t) for a, b, t, v, n in E}; E = sorted((new[a], new[b], t, v) for a, b, t, v, n in E); N = [nodes[i] for i in live]; L = len(N)
import gc; edges.clear(); gc.collect(); say("packing", L, "things", len(E), "links")
# ---- the opening map: the heaviest things and their heaviest links, pushed apart until it settles ----
CORE = min(1500, L); per = DD(list)
for k, e in enumerate(E):
    if e[0] < CORE and e[1] < CORE and (e[3] or not TYPES[e[2]][1]): per[e[0]].append((heft(e), k)); per[e[1]].append((heft(e), k))
use = {k for l in per.values() for _, k in sorted(l, reverse=True)[:5]}; ce = [E[k] for k in use]; linked = {x for e in ce for x in e[:2]}
import networkx as nx
G = nx.Graph(); G.add_weighted_edges_from((e[0], e[1], .3 + heft(e)) for e in ce); main = max(nx.connected_components(G), key=len); ids = sorted(main); ix = {q: k for k, q in enumerate(ids)}
A = np.array([(ix[e[0]], ix[e[1]]) for e in ce if e[0] in main]); w = np.array([.3 + heft(e) for e in ce if e[0] in main], np.float32); m = np.array([1 + G.degree(q) for q in ids], np.float32)
for c in nx.community.louvain_communities(G.subgraph(main), seed=4): [G.nodes[q].__setitem__("c", min(c)) for q in c]
rng = np.random.default_rng(4); cs = sorted({G.nodes[q]["c"] for q in ids}); ang = {c: 2 * math.pi * k / len(cs) for k, c in enumerate(cs)}; P = np.array([[math.cos(ang[G.nodes[q]["c"]]), math.sin(ang[G.nodes[q]["c"]])] for q in ids], np.float32) * 600 + rng.normal(0, 90, (len(ids), 2)).astype(np.float32)
rad = np.array([4 + 16 * min(1.6, math.sqrt(size[live[q]])) for q in ids], np.float32); step = 1.0
for it in range(500):
    d = P[:, None] - P[None]; r2 = (d ** 2).sum(-1) + 1; F = (d * (900 * m[:, None] * m[None] / r2)[..., None]).sum(1) * .12
    r = np.sqrt(r2); over = np.maximum(0, rad[:, None] + rad[None] + 6 - r); np.fill_diagonal(over, 0); F += (d / r[..., None] * over[..., None]).sum(1) * 6
    q = P[A[:, 1]] - P[A[:, 0]]; f = q * (w * .55)[:, None]; np.add.at(F, A[:, 0], f); np.add.at(F, A[:, 1], -f); F -= P * (.05 * m)[:, None]
    s_ = np.linalg.norm(F, axis=1, keepdims=True) + 1e-6; P += F / s_ * np.minimum(s_ / m[:, None], 60 * (1 - it / 500) + .4)
P -= np.median(P, 0)
MAP = {"i": [int(q) for q in ids], "x": [round(float(v)) for v in P[:, 0]], "y": [round(float(v)) for v in P[:, 1]], "r": [round(float(v), 1) for v in rad], "e": sorted([ix[e[0]], ix[e[1]], e[2]] for e in ce if e[0] in main)}
# ---- who they are: only offices whose records give an age or a sex ----
PEOPLE = []
def crowd(name, ds):
    s_ = [d["x"].get("sex") for d in ds if d["x"].get("sex")]; a_ = [d["x"]["age"] for d in ds if d["x"].get("age")]
    if len(s_) >= 10: PEOPLE.append([name, len(s_), sum(q == "F" for q in s_), int(np.median(a_)) if a_ else 0, sum(q >= 65 for q in a_), sum(q < 45 for q in a_)])
crowd("US Senate", [d for d in N if d["s"].endswith(", senator")]); HR = [d for d in N if d["s"].endswith(", representative")]; crowd("US House", HR)
for c_ in ("Appropriations", "Ways and Means", "Financial Services", "Armed Services", "Budget", "Energy and Commerce"): crowd("House " + c_ + " Committee", [d for d in HR if any(c_ in q for q in d["x"].get("com", []))])
crowd("UK House of Commons", [d for d in N if d["id"][:3] == "um:"])
OUT.mkdir(parents=True, exist_ok=True); subprocess.run(["rm", "-rf", str(OUT / "d")])
SRC = {"us": ["USAspending.gov", "https://www.usaspending.gov"], "fec": ["Federal Election Commission", "https://www.fec.gov/data/browse-data/?tab=bulk-data"], "irs": ["IRS nonprofit returns", "https://www.irs.gov/charities-non-profits/form-990-series-downloads"], "lda": ["US lobbying disclosures", "https://lda.gov"], "cra": ["Canada Revenue Agency", "https://open.canada.ca/data/en/dataset?q=list+of+charities"], "ec": ["Elections Canada", "https://www.elections.ca/content.aspx?section=fin&dir=oda&document=index&lang=e"], "cac": ["Canadian federal contracts", "https://search.open.canada.ca/contracts/"], "uk": ["UK Electoral Commission", "https://search.electoralcommission.org.uk"], "sipri": ["SIPRI Arms Industry Database", "https://www.sipri.org/databases/armsindustry"], "fara": ["US foreign agent filings", "https://efile.fara.gov"], "s117": ["US universities’ foreign money", "https://www.foreignfundinghighered.gov"], "votes": ["Senate and House roll calls", "https://www.senate.gov/legislative/votes_new.htm"], "ptr": ["House share trade reports", "https://disclosures-clerk.house.gov/FinancialDisclosure"], **({"sec": ["SEC fund and insider filings", "https://www.sec.gov/data-research"]} if (RAW / "sec_holdings.json").exists() else {}), "wbk": ["World Bank contracts", "https://financesone.worldbank.org"], "eut": ["EU Transparency Register", "https://transparency-register.europa.eu"], "wd": ["Wikidata, for other spy agencies and heads of state", "https://www.wikidata.org"]}
total = C(); [total.update({TYPES[t][0]: v}) for *_, t, v in E]
late = sorted({a for (a, k), y in YEAR.items() if y < FY and k == "grant"} & {d["n"] for d in N})
meta = {"made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "kinds": KINDS, "types": TYPES, "n": L, "links": len(E), "count": [sum(d["k"] == k for d in N) for k in range(len(KINDS))], "total": total, "fy": FY, "late": late, "cfy": CFY, "cycle": time.gmtime().tm_year + time.gmtime().tm_year % 2, "arms": AY, "sec": (RAW / "sec_holdings.json").exists(), "lobyear": LY, "lobn": len(LB), "returns": len(best), "gifts": seen, "trades": ntr, "udate": UD, "people": PEOPLE, "scans": sum(x["scan"] for x in TR.values()), "src": SRC, "wd": WD}
top = {}
ys_ = [YRS_.get(ORIG[e[:3]], {}) for e in E]; dump(OUT / "hist.json", {"y0": Y0, "y1": Y1, "c": [len(h) for h in ys_], "y": [y - Y0 for h in ys_ for y in sorted(h)], "v": [round(h[y]) for h in ys_ for y in sorted(h)]})
subprocess.run(["rm", "-rf", str(OUT / "e")])
def refs(e):
    l = sorted(CITE.get(ORIG[e[:3]], []), key=lambda q: -q[0]); out = []
    for _, q in l:
        if list(q) not in out: out.append(list(q))
        if len(out) == 4: break
    return out
for k0 in range(0, len(E), 500): dump(OUT / "e" / f"{k0 // 500}.json", [refs(e) for e in E[k0:k0 + 500]])
meta["w8"] = {t: float(v) for t, v in W8.items()}; meta["soft"] = SOFT; bare = C(TYPES[e[2]][0] for e in E if not CITE.get(ORIG[e[:3]])); say("links with no source record", dict(bare), "with years", sum(bool(h) for h in ys_))
def rank(name, val, k=60, ok=lambda d: True):
    l, had = [], set()
    for v, i in sorted(((val(d), i) for i, d in enumerate(N) if ok(d) and val(d)), reverse=True):
        t = (who(N[i]["n"]), round(v / 1e6))                # one leader on several related returns is listed once
        if name == "pay" and t in had: continue
        had.add(t); l.append([i, v])
        if len(l) == k: break
    top[name] = l
g = lambda f: (lambda d: d["x"].get(f, 0)); io_ = [C() for _ in range(L)]
for a, b, t, v in E: io_[a][(t, 0)] += v; io_[b][(t, 1)] += v
for i, d in enumerate(N): d["io"] = io_[i]
way = lambda t, s: (lambda d: d["io"][(TX[t], s)])
rank("contract", way("contract", 1), 100); rank("given", g("given"), 60, lambda d: d["k"] == PER); rank("orggiven", g("given"), 60, lambda d: d["k"] not in (PER, PAC)); rank("lobby", g("lobby")); rank("arms", g("arms"), 100); rank("gave", g("gave")); rank("pay", g("pay"), 60, lambda d: d["k"] == PER); rank("politics", way("politics", 1), 60, lambda d: d["k"] == POL); rank("against", way("against", 1)); rank("for", way("for", 1)); rank("ca_contract", way("ca_contract", 1)); rank("crev", g("crev")); rank("uk", g("ukgiven")); rank("door", g("door")); rank("gov", g("gov")); rank("ctrl", g("ctrl"), 100); rank("news", way("gift", 1), 100, lambda d: d["x"].get("news")); rank("foreign", g("foreign")); rank("bought", lambda d: d["x"].get("trad", [0])[0]); rank("tv", g("tv")); rank("fund", g("fund")); rank("eul", g("eul")); rank("wb", way("wb", 1)); rank("uni", way("uni", 0), 60, lambda d: d["k"] == NAT); rank("fara", lambda d: active.get(d["n"], 0) if d["k"] == NAT else 0)
# ---- what is rising and what is falling: the last full year against the three before it ----
TREND = {}
def trend(name, H, lo, y):
    out = []
    for i, h in H.items():
        m = sum(h.get(q, 0) for q in range(y - 3, y)) / 3; v = h.get(y, 0)
        if max(m, v) >= lo: out.append([i, round(m), round(v), [round(h.get(q, 0)) for q in range(max(Y0, y - 9), y + 1)]])
    up = sorted((q for q in out if q[2] > q[1] * 1.25), key=lambda q: q[1] - q[2])[:25]; dn = sorted((q for q in out if q[2] < q[1] * .8), key=lambda q: q[2] - q[1])[:25]; TREND[name] = {"y": y, "y0": max(Y0, y - 9), "up": up, "down": dn}
def total_of(t, side, only=None):
    H = DD(C)
    for e, h in zip(E, ys_):
        if e[2] == TX[t] and (only is None or e[side] in only): H[e[side]].update(h)
    return H
fl = {i for i, d in enumerate(N) if d["k"] == NP}
trend("contract", total_of("contract", 1), 2e8, FY); trend("agency", total_of("contract", 0), 1e8, FY); trend("grant", total_of("grant", 1, fl), 2e7, FY - 1); trend("uni", total_of("uni", 0), 5e6, Y1 - 1); trend("school", total_of("uni", 1), 5e6, Y1 - 1); trend("wb", total_of("wb", 1), 2e7, Y1 - 1); trend("ca_contract", total_of("ca_contract", 1), 2e7, Y1 - 1)
trend("arms", {i: {y: v * 1e6 for y, v in d["x"]["armsh"]} for i, d in enumerate(N) if d["x"].get("armsh")}, 5e8, AY); meta["trend"] = TREND
dump(OUT / "core.json", {**meta, "map": MAP, "top": top, "names": {str(i): [N[i]["n"], N[i]["k"], N[i]["s"]] for i in {*MAP["i"], *(i for l in top.values() for i, _ in l), *(q[0] for t in TREND.values() for w in ("up", "down") for q in t[w])}}})
# columns: names in one string, then every link as three runs of small numbers
o, last_ = [[], [], [], []], 0
for a, b, t, v in E: o[0].append(a - last_); last_ = a; o[1].append(b); o[2].append(t); o[3].append(v)
dump(OUT / "all.json", {"n": "\n".join(d["n"].replace("\n", " ") for d in N), "k": "".join("0123456789a"[d["k"]] for d in N), "s": "\n".join(d["s"] for d in N), "p": "\n".join(d["p"] for d in N), "a": o[0], "b": o[1], "t": o[2], "v": o[3]})
same_ = DD(list)                               # the same name in charge of several things: shown as a question, never as a fact
for i, l in team.items():
    if i in new:
        for n, t, *_ in l:
            w = plain(person(n)).split()
            if len(w) >= 2 and len(n) > 7: same_[" ".join(w)].append((new[i], t))
B = 100
for s0 in range(0, L, B):
    out = []
    for i in range(s0, min(L, s0 + B)):
        q = live[i]; x = {k: v for k, v in N[i]["x"].items() if v not in ("", None, [], 0)}; e = {}
        if team.get(q):
            pp = []
            for n, t, pay, src in team[q]:
                also = sorted({a for a, _ in same_.get(" ".join(plain(person(n)).split()), []) if a != i}); pp.append([n, t[:70], round(pay), src] + ([also[:4]] if 0 < len(also) <= 4 else []))
            x["team"] = pp
        if subs.get(q): x["subs"] = [[n, round(v)] for n, v in subs[q].most_common(8)]
        if issues.get(q): x["issues"] = [a for a, _ in issues[q].most_common(8)]
        if doors.get(q): x["doors"] = [[n, *v] for n, v in list(doors[q].items())[:40]]
        out.append(x)
    dump(OUT / "d" / f"{s0 // B}.json", out)

# ================= the hunt =================
D = Desk("money-flows"); go = lambda d: {"n": N.index(d)}; BIGC = [d for d in N if d["x"].get("arms") or d["io"][(TX["contract"], 1)] > 3e8]; SF = "USAspending.gov"; name = lambda d: d["n"]; usd = lambda v: num(v, "$")
arm = [d for d in N if "Armed Services" in str(d["x"].get("com", "")) or "Armed Services" in str(d["x"].get("com"))]; hs = [d for d in N if d["s"].endswith("representative")]; defence = {i for i, d in enumerate(N) if d["x"].get("arms")}
dg = C(); [dg.update({b: v}) for a, b, t, v in E if t == TX["politics"] and a in defence]; NI = {id(d): i for i, d in enumerate(N)}
A1 = [dg[NI[id(d)]] for d in hs if any("Armed Services" in c for c in d["x"].get("com", []))]; A0 = [dg[NI[id(d)]] for d in hs if not any("Armed Services" in c for c in d["x"].get("com", []))]
CY = meta["cycle"]; FE = f"Federal Election Commission, {CY - 1} and {CY}"
if len(A1) > 20 and np.mean(A0):
    r = np.mean(A1) / np.mean(A0); rng = np.random.default_rng(1); al = np.array(A1 + A0, float); ch = np.mean([(lambda p: np.mean(p[:len(A1)]) - np.mean(p[len(A1):]))(rng.permutation(al)) >= np.mean(A1) - np.mean(A0) for _ in range(2000)]); D.tested("committee comparison", 1)
    if r > 1.3 and ch < .01: D.add("armed", "gap", "US House", f"Arms makers’ PACs give {r:.1f} times as much to the members who oversee the military", f"House Armed Services members got {usd(np.mean(A1))} each on average, against {usd(np.mean(A0))} for everyone else.", {"k": "bars", "u": "$", "rows": [["Armed Services", round(np.mean(A1)), 1], ["Other members", round(np.mean(A0))]]}, .97, f"Shuffling the members 2,000 times gave a gap this large {ch * 100:.1f}% of the time.", "Members may join the committee because their district already has bases and plants. Donations do not show that votes were bought.", FE + ". SIPRI’s list of arms makers. House Clerk.")
for d in N:
    if d["s"] != "US agency": continue
    i = NI[id(d)]; l = sorted(((v, b) for a, b, t, v in E if a == i and t == TX["contract"]), reverse=True); T = sum(v for v, _ in l); D.tested("agency concentration", 1); full = next((a for n_, k_, y_, a, *_ in S.get("years", []) if n_ == d["n"] and k_ == "contract" and y_ == FY), 0); T = max(T, full)
    if T < 3e9 or len(l) < 30: continue
    sh = l[0][0] / T
    if sh > .22: D.add("conc:" + d["id"], "gap", d["n"], f"{N[l[0][1]]['n']} takes {sh * 100:.0f}% of contract money at {d['n']}", f"{usd(l[0][0])} of {usd(T)}{'' if full else ' among its largest contractors'} in fiscal {FY}.", {"k": "bars", "u": "$", "rows": [[N[b]["n"], v, int(k == 0)] for k, (v, b) in enumerate(l[:7])]}, min(.93, .55 + sh * .7), "One company’s total, with its subsidiaries, over the agency’s total.", "Classified contracts are not in the public record. One long project can fill a single year.", SF, "conc", go={"n": i})
gl = sorted((d["x"]["given"], NI[id(d)]) for d in N if d["k"] == PER and d["x"].get("given"))[::-1]
if gl:
    t10 = sum(v for v, _ in gl[:10]); al_ = sum(v for v, _ in gl); D.add("top10", "record", "US politics", f"Ten people gave {usd(t10)} to federal politics in two years", f"That is {t10 / al_ * 100:.0f}% of everything from the {len(gl):,} people who gave $100,000 or more.", {"k": "bars", "u": "$", "rows": [[N[i]["n"], v, int(k == 0)] for k, (v, i) in enumerate(gl[:10])]}, .95, "Adds up every itemized donation under one name, minus refunds.", "Couples are counted apart. Money routed through nonprofits that hide their donors is missing.", FE, go={"n": gl[0][1]})
for d in N:
    x = d["x"]; D.tested("revolving door", 1 if x.get("lobn") else 0)
    if x.get("lobn", 0) >= 12 and x["door"] / x["lobn"] >= .6: r = x["door"] / x["lobn"]; D.add("door:" + d["id"], "odd", d["n"], f"{x['door']} of {d['n']}’s {x['lobn']} lobbyists have listed a past government job", f"It reported {usd(x.get('lobby', 0))} of lobbying in {LY}.", {"k": "pie", "u": "", "rows": [["Listed a government job", x["door"], 1], ["Did not", x["lobn"] - x["door"]]]}, min(.92, .4 + r * .3 + min(.25, x["lobn"] / 300)), "Counts people named on the filings, in house and hired firms.", "Lobbyists list jobs from the past 20 years, and usually only on their first filing, so the real share may be higher.", "Lobbying Disclosure Act filings, lda.gov", "door", go={"n": NI[id(d)]})
gr_ = sorted(((d["x"]["armsh"][-1][1] / d["x"]["armsh"][-2][1] - 1, d) for d in N if len(d["x"].get("armsh", [])) > 1 and d["x"]["armsh"][-2][0] == AY - 1), key=lambda q: -q[0]); D.tested("arms makers", len(gr_))
for g_, d in gr_[:6]: h = d["x"]["armsh"]; D.add("arms:" + d["id"], "trend", d["p"], f"{d['n']}’s arms sales rose {g_ * 100:.0f}% in {AY}", f"From {usd(h[-2][1] * 1e6)} to {usd(h[-1][1] * 1e6)}.", {"k": "line", "x0": h[0][0], "u": "$", "s": [{"n": d["n"], "v": [(dict(h).get(y) or 0) * 1e6 or None for y in range(h[0][0], AY + 1)], "hi": 1}]}, min(.9, .5 + g_ * .6), "Year-on-year change among SIPRI’s top 100.", "In current dollars, not adjusted for inflation. Mergers and exchange rates can cause a jump.", "SIPRI Arms Industry Database", "arms", go={"n": NI[id(d)]})
dep = [d for d in N if d["x"].get("rev", 0) > 1e8 and d["x"].get("gov", 0) / d["x"]["rev"] > .9]; lg = [d for d in N if d["x"].get("rev", 0) > 1e8]; D.tested("nonprofits", len(lg))
if dep: dep.sort(key=lambda d: -d["x"]["gov"]); D.add("dep", "odd", "US nonprofits", f"{len(dep)} large US nonprofits get over 90% of their money from government grants", f"Out of {len(lg):,} with more than $100 million a year.", {"k": "bars", "u": "$", "rows": [[d["n"], d["x"]["gov"], int(k == 0)] for k, d in enumerate(dep[:8])]}, .86, "Government grants divided by total revenue on each group’s own tax return.", "Many are built to carry out government programs, so this can be by design.", "IRS Form 990", go={"n": NI[id(dep[0])]})
pay = [(math.log10(d["x"]["rev"]), math.log10(l[0][2]), d, l[0]) for d in N if d["x"].get("rev", 0) > 1e8 for l in [team[live[NI[id(d)]]]] if l and l[0][3] == "irs" and l[0][2] > 5e4]; D.tested("leaders’ pay", len(pay))
if len(pay) > 200:
    X, Y = np.array([p[0] for p in pay]), np.array([p[1] for p in pay]); c_ = np.polyfit(X, Y, 1); z = Y - np.polyval(c_, X)
    for k in np.argsort(-z)[:6]:
        d, l = pay[k][2:]; tm = 10 ** z[k]; near = np.argsort(np.abs(X - X[k]))[:80]; near = np.unique(np.append(near, k)); D.add("pay:" + d["id"], "odd", d["n"], f"{d['n']} paid its top person {usd(l[2])}, about {tm:.0f} times the norm for its size", f"Title on the return: {l[1]}. Year ending {d['x']['end']}.", {"k": "strip", "u": "$", "v": [round(10 ** Y[j]) for j in near], "names": [pay[j][2]["n"] for j in near], "hi": int(np.where(near == k)[0][0])}, min(.88, .5 + z[k] * .45), "Compared with what US nonprofits of similar revenue pay the leader listed first. Leaves out leaders also paid by related organisations.", "One year can include a retirement payout or deferred pay earned over many years.", "IRS Form 990", "pay", go={"n": NI[id(d)]})
sp = []
for d in N:
    if d["k"] in (CO, UNI):
        r = C(); i = NI[id(d)]
        if d["io"][(TX["politics"], 0)] < 5e5: continue
        for a, b, t, v in E:
            if a == i and t == TX["politics"] and N[b]["x"].get("party") in ("R", "D"): r[N[b]["x"]["party"]] += v
        if sum(r.values()) > 5e5: sp.append((r["R"] / sum(r.values()), sum(r.values()), d))
D.tested("PAC splits", len(sp)); co = [q for q in sp if q[2]["k"] == CO]
if len(co) > 25: even = sorted(co, key=lambda q: abs(q[0] - .5))[:1][0]; D.add("split", "link", "Company PACs", f"{sum(.4 <= q[0] <= .6 for q in co)} of {len(co)} big corporate donors split their money almost evenly between the parties", f"{even[2]['n']} came closest to the middle, with {even[0] * 100:.0f}% to Republicans.", {"k": "strip", "u": "%", "v": [round(q[0] * 100, 1) for q in co], "names": [q[2]["n"] for q in co], "hi": co.index(even)}, .84, "Share to Republicans among companies giving $500,000 or more.", "Counts gifts of any size to politicians and party groups we could place with a party.", FE, go={"n": NI[id(even[2])]})
ag = sorted(((d["io"][(TX["against"], 1)], NI[id(d)]) for d in N if d["k"] == POL), reverse=True)[:8]
if ag and ag[0][0]: D.add("against", "record", "US elections", f"Outside groups spent {usd(ag[0][0])} against {N[ag[0][1]]['n']}", f"More than against anyone else in the {CY} cycle.", {"k": "bars", "u": "$", "rows": [[N[i]["n"], v, int(k == 0)] for k, (v, i) in enumerate(ag)]}, .83, "Adds up spending reported in notices and summary filings, using the fuller of the two for each group.", "Groups that never name a candidate directly do not have to report.", FE, go={"n": ag[0][1]})
uk_ = sorted(((d["x"]["ukgiven"], NI[id(d)]) for d in N if d["x"].get("ukgiven")), reverse=True); UT = sum(ug.values())
if uk_: s2 = sum(v for v, _ in uk_[:2]) / UT; D.add("uk", "gap", "United Kingdom", f"Two donors account for {s2 * 100:.0f}% of reported UK political donations", f"{N[uk_[0][1]]['n']} and {N[uk_[1][1]]['n']}, out of £{UT / 1e6:.0f} million since January {time.gmtime().tm_year - 1}.", {"k": "bars", "u": "", "rows": [[N[i]["n"], v, int(k < 2)] for k, (v, i) in enumerate(uk_[:8])]}, .9, "Donations accepted by parties and politicians, leaving out public funds.", "In pounds. Only donations above the reporting limit are listed.", "UK Electoral Commission", go={"n": uk_[0][1]})
cp = [(d, d["x"]["raised"]) for d in N if d["x"].get("raised")]; yl = max((y for _, r in cp for y, v in r if v > 1e7), default=0); cp = [(d, dict(r)) for d, r in cp if dict(r).get(yl)]
if cp: cp.sort(key=lambda q: -q[1][yl]); y0 = yl - 11; D.add("caparty", "trend", "Canada", f"{cp[0][0]['n']} raised the most in {yl}: {usd(cp[0][1][yl])}", "Canada bans company and union donations, and caps what one person can give, so there are no megadonors.", {"k": "line", "x0": y0, "u": "$", "s": [{"n": d["n"].replace(" of Canada", ""), "v": [r.get(y) for y in range(y0, yl + 1)], **({"hi": 1} if k == 0 else {})} for k, (d, r) in enumerate(cp[:3])]}, .8, "Money and goods reported by each registered party.", "In Canadian dollars. The newest year can still be revised.", "Elections Canada", go={"n": NI[id(cp[0][0])]})
dk = sorted(((sum(v for a, b, t, v in E if a == i and t == TX["politics"] and N[b]["k"] == PAC), i) for i, d in enumerate(N) if d["s"] in ("Advocacy group", "Trade group") and d["io"][(TX["politics"], 0)] > 1e6), reverse=True); dk = [q for q in dk if q[0] > 1e6]; D.tested("nonprofits funding PACs", len(dk))
if len(dk) > 5: D.add("dark", "odd", "US politics", f"{len(dk)} nonprofits that can hide their donors put {usd(sum(v for v, _ in dk))} into political committees", f"The largest was {N[dk[0][1]]['n']}, with {usd(dk[0][0])}.", {"k": "bars", "u": "$", "rows": [[N[i]["n"], v, int(k == 0)] for k, (v, i) in enumerate(dk[:8])]}, .94, "Advocacy and trade groups on IRS records, matched by name to donors on FEC records.", "Hiding donors is legal for these groups. Some publish theirs anyway. Matched by name, so a few may be missing.", FE + ". IRS Form 990", go={"n": dk[0][1]})
i = next((k for k, d in enumerate(N) if d["id"] == "cg:National Defence"), None)
if i is not None: l = sorted(((v, b) for a, b, t, v in E if a == i and t == TX["ca_contract"]), reverse=True); T = sum(v for v, _ in l); D.add("dnd", "gap", "Canada", f"{N[l[0][1]]['n']} holds the most National Defence contract value", f"{usd(l[0][0])} of {usd(T)} in contracts worth $5 million or more, signed or changed in {CFY[0]} and {CFY[1]}.", {"k": "bars", "u": "$", "rows": [[N[b]["n"], v, int(k == 0)] for k, (v, b) in enumerate(l[:8])]}, .85, "Takes the latest value of each contract, so changes are not counted twice.", "In Canadian dollars. These are whole-life values, not one year’s spending.", "Government of Canada, contracts over $10,000", go={"n": i})
TW = {"contract": ("US contracts", "{n}’s US contracts {d} {p}", SF, "Compares fiscal {y} with the three years before."), "uni": ("US universities", "Money from {n} to US universities {d} {p}", "US Department of Education, Section 117", "Compares {y} with the three years before."), "ca_contract": ("Canada", "New Canadian federal contracts to {n} {d} {p}", "Government of Canada, contracts over $10,000", "By the year each contract was signed."), "grant": ("US nonprofits", "US government grants to {n} {d} {p}", SF, "Compares fiscal {y} with the three years before."), "wb": ("World Bank", "World Bank-funded work for {n} {d} {p}", "World Bank contract awards", "Compares {y} with the three years before.")}
for k, (pl, hd, sr, hw) in TW.items():
    T_ = TREND[k]; D.tested("trends", len(T_["up"]) + len(T_["down"]))
    for w in ("up", "down"):
        for i, m_, v, h in [q for q in T_[w] if q[1] > 0 and q[2] > 0 and len(q[3]) > 4 and all(q[3][-4:-1]) and max(q[3][-4:-1]) < 2.1 * q[1] and (q[2] > max(q[3][-4:-1]) if w == "up" else q[1] * .06 < q[2] < min(q[3][-4:-1]))][:3]:      # a real move, not one odd year
            pc_ = (v / m_ - 1) * 100; D.add(f"tr:{k}:{w}:{N[i]['id']}", "trend", pl, hd.format(n=N[i]["n"], d="rose" if w == "up" else "fell", p=f"{abs(pc_):.0f}%" if pc_ < 300 else f"to {v / m_:.0f} times the usual"), f"{usd(v)} in {T_['y']}, against {usd(m_)} a year over the three years before.", {"k": "line", "x0": T_["y"] - len(h) + 1, "u": "$", "s": [{"n": N[i]["n"], "v": h, "hi": 1}]}, min(.96, .6 + min(.3, abs(math.log(v / m_)) * .15) + min(.06, max(0, math.log10(max(v, m_) / 1e7)) * .03)), hw.format(y=T_["y"]), "One large deal can swing a year, and a merger or new name can look like a jump." + (" In Canadian dollars." if k == "ca_contract" else ""), sr, "tr" + k + w, go={"n": i})
ap = next((q for q in PEOPLE if "Appropriations" in q[0]), None)
if ap: D.add("women", "gap", "US House", f"{ap[2]} of the {ap[1]} House members who write the spending bills are women", f"Half of the committee is {ap[3]} or older.", {"k": "bars", "u": "%", "rows": [[q[0].replace(" Committee", "").replace("House of Commons", "Commons"), round(q[2] / q[1] * 100), int(q is ap)] for q in PEOPLE]}, .82, "Share of members recorded as women.", "Sex and birth dates come from legislative records. Vacant seats are left out.", "Clerk of the House, congress-legislators, UK Parliament")
nw = C(); nn = DD(set)
for a, b, t, v in E:
    if t == TX["gift"] and N[b]["x"].get("news"): nw[a] += v; nn[a].add(b)
if nw: l = nw.most_common(8); D.add("news", "gap", "Newsrooms", f"{N[l[0][0]]['n']} gave more to news and media nonprofits than any other funder", f"{usd(l[0][1])} to {len(nn[l[0][0]])} of them. {sum(1 for d in N if d['x'].get('news'))} outlets here have a traceable funder.", {"k": "bars", "u": "$", "rows": [[N[i]["n"], v, int(k == 0)] for k, (i, v) in enumerate(l)]}, .93, "Grants on each funder’s own tax return to groups the IRS files under television, radio, publishing or news.", "Donor-advised funds pass on other people’s money, so the real donor is hidden. A grant does not show it shaped any story.", "IRS Forms 990 and 990-PF", go={"n": l[0][0]})
ut = sorted(((d["io"][(TX["uni"], 0)], i) for i, d in enumerate(N) if d["k"] == NAT), reverse=True)[:8]
if ut: D.add("uni", "record", "US universities", f"{N[ut[0][1]]['n']} is the largest foreign source of money reported by US universities", f"{usd(ut[0][0])} on file, through {UD}.", {"k": "bars", "u": "$", "rows": [[N[i]["n"], v, int(k == 0)] for k, (v, i) in enumerate(ut)]}, .92, "Adds up gifts and contracts of at least $1 million per university and country.", "Covers every year on file, in dollars of the time. Much of it pays for overseas campuses. Schools report it themselves.", "US Department of Education, Section 117", go={"n": ut[0][1]})
fc = active.most_common(8); D.add("fara", "record", "Washington", f"{fc[0][0]} has the most clients on the US foreign agent register", f"{fc[0][1]} active clients. {sum(active.values())} are registered in all.", {"k": "bars", "u": "", "rows": [[n, v, int(k == 0)] for k, (n, v) in enumerate(fc)]}, .88, "Counts clients whose registration has not ended.", "Registering is legal and required. Tourism and trade offices are included. Secret influence would not be here.", "US Department of Justice, FARA", go={"n": next(i for i, d in enumerate(N) if d["k"] == NAT and d["n"] == fc[0][0])})
aset = {i for i, d in enumerate(N) if any("Armed Services" in c for c in d["x"].get("com", []))}; tr = C(); 
for a, b, t, v in E:
    if a in aset and t in (TX["buy"], TX["sell"]) and N[b]["x"].get("arms"): tr[a] += v
D.tested("share trades", ntr)
if tr: l = tr.most_common(8); D.add("trade", "odd", "US House", f"{len(tr)} members of the House Armed Services Committee reported trading arms makers’ shares", f"Out of {len(aset)} on the committee, in {CY - 1} and {CY}.", {"k": "bars", "u": "$", "rows": [[N[i]["n"], v, 0] for i, v in l]}, .94, "Companies on SIPRI’s top 100 list. Values are the lowest each report allows, since members only give a range.", "Trades can be made by a spouse, or by a manager without the member choosing. Trading is legal if it is reported and not based on inside information.", "Clerk of the House, periodic transaction reports", go={"n": l[0][0]})
D.stamp(json.loads((OUT.parent / "old_desk.json").read_text()) if (OUT.parent / "old_desk.json").exists() else None); dump(OUT / "desk.json", D.file(D.ranked()))
say("done", {k: v for k, v in meta["total"].items()}, "findings", len(D.all)); [print(" ", f["s"], f["h"]) for f in D.ranked()]
print("bytes", {f.name: f.stat().st_size for f in OUT.iterdir() if f.is_file()}, "details", sum(f.stat().st_size for f in (OUT / "d").iterdir()))
