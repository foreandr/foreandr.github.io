"""Downloads what Money Flows is built from. Official sources, except Wikidata for heads of agencies and states.
Run: python collector/moneyflows_get.py RAW [part ...]   parts: fec irs canada uk congress arms agencies spending codes foreign votes trades senate sec worldbank eulobby lobby_names lobbying
"""
import concurrent.futures as cf, csv, html, io, json, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, zipfile, zlib
from pathlib import Path
import xml.etree.ElementTree as ET
RAW = Path(sys.argv[1]); RAW.mkdir(parents=True, exist_ok=True); UA = "power-graph-research/1.0"
NOW = time.gmtime(); CYCLE = NOW.tm_year + NOW.tm_year % 2; FY = NOW.tm_year if NOW.tm_mon >= 12 else NOW.tm_year - 1   # Pentagon contracts arrive 90 days late, so the last full US budget year is only whole from December

LOCK, LAST = threading.Lock(), {}
PACE = {"api.usaspending.gov": .3, "lda.gov": 4.5}      # seconds between questions; it shuts the door for a while if asked faster
def ask(url, body=None, tries=5, t=120):
    host = urllib.parse.urlsplit(url).netloc
    for k in range(tries):
        if host in PACE:
            with LOCK: w = LAST.get(host, 0) + PACE[host] - time.time(); LAST[host] = max(time.time(), LAST.get(host, 0) + PACE[host])
            if w > 0: time.sleep(w)
        try:
            r = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"User-Agent": UA, "Accept": "application/json, */*", **({"Content-Type": "application/json"} if body is not None else {})})
            with urllib.request.urlopen(r, timeout=t) as q: return q.read()
        except urllib.error.HTTPError as e:
            if e.code == 403 and host in PACE and k < 3: time.sleep(60 * (k + 1)); continue
            if e.code in (400, 401, 403, 404): raise
            wait = int(e.headers.get("Retry-After") or 0) if e.code == 429 else 0; time.sleep(max(wait, 3 * 2 ** k))
        except Exception: time.sleep(3 * 2 ** k)
    raise RuntimeError("no answer from " + url[:120])
J = lambda *a, **k: json.loads(ask(*a, **k))
def grab(url, name):
    p = RAW / name
    if p.exists() and p.stat().st_size and time.time() - p.stat().st_mtime < 5 * 864e2: return p
    subprocess.run(["curl", "-sSfL", "--retry", "6", "--retry-all-errors", "-A", UA, "-o", str(p) + ".part", url], check=True); Path(str(p) + ".part").rename(p); return p
def fresh(n): p = RAW / n; return p.exists() and time.time() - p.stat().st_mtime < 5 * 864e2
def save(name, o): (RAW / name).write_text(json.dumps(o, ensure_ascii=False)); print(name, len(o), flush=True)

def fec():
    for f in ("cn", "cm", "ccl", "pas2", "indiv"): grab(f"https://www.fec.gov/files/bulk-downloads/{CYCLE}/{f}{CYCLE % 100:02d}.zip", f"{f}.zip")
    grab(f"https://www.fec.gov/files/bulk-downloads/{CYCLE}/independent_expenditure_{CYCLE}.csv", "ie.csv")      # 24 and 48-hour notices, weeks ahead of the summary file

# ---- nonprofit tax returns: who runs them, what they earn, whom they give to ----
def local(t): return t.rsplit("}", 1)[-1]
def one(b):
    try: root = ET.fromstring(b)
    except ET.ParseError: return None
    for e in root.iter(): e.tag = local(e.tag)
    h = root.find("ReturnHeader"); d = root.find("ReturnData")
    if h is None or d is None: return None
    f = h.find("Filer"); T = lambda n, *p: next((x.text.strip() for q in p if (x := n.find(q)) is not None and x.text), "")
    nm = lambda n: " ".join(x for x in (T(n, "BusinessName/BusinessNameLine1Txt", "RecipientBusinessName/BusinessNameLine1Txt"), T(n, "BusinessName/BusinessNameLine2Txt", "RecipientBusinessName/BusinessNameLine2Txt")) if x)
    I = lambda s: int(float(s)) if re.fullmatch(r"-?\d+(\.\d+)?", s or "") else 0
    kind = T(h, "ReturnTypeCd"); o = {"ein": T(f, "EIN"), "n": nm(f), "k": kind, "end": T(h, "TaxPeriodEndDt"), "st": T(f, "USAddress/StateAbbreviationCd"), "city": T(f, "USAddress/CityNm"), "p": [], "g": []}
    if kind == "990":
        r = d.find("IRS990")
        if r is None: return None
        o.update(rev=I(T(r, "CYTotalRevenueAmt")), ast=I(T(r, "TotalAssetsEOYAmt")), gov=I(T(r, "GovernmentGrantsAmt")), gave=I(T(r, "CYGrantsAndSimilarPaidAmt")), con=I(T(r, "CYContributionsGrantsAmt")), sec="501c3" if r.find("Organization501c3Ind") is not None else "501c" + (r.find("Organization501cInd").get("organization501cTypeTxt", "") if r.find("Organization501cInd") is not None else ""), web=T(r, "WebsiteAddressTxt"))
        for p in r.findall("Form990PartVIISectionAGrp"):
            n = T(p, "PersonNm")
            if n: o["p"].append([n, T(p, "TitleTxt"), I(T(p, "ReportableCompFromOrgAmt")) + I(T(p, "ReportableCompFromRltdOrgAmt")) + I(T(p, "OtherCompensationAmt")), 1 if p.find("OfficerInd") is not None else 2 if p.find("IndividualTrusteeOrDirectorInd") is not None else 0, 1 if p.find("FormerOfcrDirectorTrusteeInd") is not None else 0, I(T(p, "ReportableCompFromRltdOrgAmt"))])
        s = d.find("IRS990ScheduleI")
        if s is not None:
            for g in s.findall("RecipientTable"): o["g"].append([T(g, "RecipientEIN"), nm(g), I(T(g, "CashGrantAmt")) + I(T(g, "NonCashAssistanceAmt")), T(g, "USAddress/StateAbbreviationCd"), T(g, "PurposeOfGrantTxt")[:80]])
    elif kind == "990PF":
        r = d.find("IRS990PF")
        if r is None: return None
        o.update(rev=I(T(r, "AnalysisOfRevenueAndExpenses/TotalRevAndExpnssAmt")), ast=I(T(r, "Form990PFBalanceSheetsGrp/TotalAssetsEOYAmt")), gave=I(T(r, "AnalysisOfRevenueAndExpenses/ContriPaidRevAndExpnssAmt", "AnalysisOfRevenueAndExpenses/ContriPaidDsbrsChrtblAmt")), sec="foundation")
        for p in r.iter("OfficerDirTrstKeyEmplGrp"):
            n = T(p, "PersonNm")
            if n: o["p"].append([n, T(p, "TitleTxt"), I(T(p, "CompensationAmt")), 1, 0, 0])
        for g in r.iter("GrantOrContributionPdDurYrGrp"): o["g"].append(["", nm(g), I(T(g, "Amt")), T(g, "RecipientUSAddress/StateAbbreviationCd"), T(g, "GrantOrContributionPurposeTxt")[:80]])
    else: return None
    return o
def big(o): return o["rev"] >= 2e7 or o["ast"] >= 5e7 or o["gave"] >= 2e6
def members(p):
    """IRS zips use a compression some Python builds refuse, so fall back to unzip."""
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            if n.endswith(".xml"): yield z.read(n)
def irszip(u):
    p = RAW / "irs" / u.rsplit("/", 1)[-1]; out = p.with_suffix(".jsonl")
    if out.exists(): return out.name
    subprocess.run(["curl", "-sSfL", "--retry", "6", "--retry-all-errors", "-A", UA, "-o", str(p), u], check=True); n = k = 0
    d = None
    try: src = members(p); first = next(src)
    except (NotImplementedError, zipfile.BadZipFile, zlib.error):
        d = p.with_suffix(".d"); d.mkdir(exist_ok=True); subprocess.run(["unzip", "-qoj", str(p), "-d", str(d)], check=True); src = (x.read_bytes() for x in d.iterdir()); first = next(src)
    with open(str(out) + ".part", "w") as w:
        for b in (x for s in ((first,), src) for x in s):
            n += 1
            if b"<ReturnTypeCd>990</" not in b and b"<ReturnTypeCd>990PF</" not in b: continue
            o = one(b)
            if o and big(o): w.write(json.dumps(o, ensure_ascii=False) + "\n"); k += 1
    Path(str(out) + ".part").rename(out); p.unlink()
    if d: subprocess.run(["rm", "-rf", str(d)])
    return f"{out.name}: kept {k} of {n}"
def irs():
    (RAW / "irs").mkdir(exist_ok=True); page = ask("https://www.irs.gov/charities-non-profits/form-990-series-downloads").decode(); y = NOW.tm_year
    urls = [u for u in sorted(set(re.findall(r"https://apps\.irs\.gov/pub/epostcard/990/xml/\d{4}/[^\"]+?\.zip", page))) if int(re.search(r"xml/(\d{4})/", u)[1]) >= y - 1]
    with cf.ProcessPoolExecutor(4) as ex:
        for r in ex.map(irszip, urls): print(r, flush=True)

def canada():
    pk = J("https://open.canada.ca/data/api/3/action/package_search?q=title:%22List+of+charities%22&rows=60")["result"]["results"]; ys = sorted(((int(p["title"][:4]), p["id"], p) for p in pk if re.match(r"\d{4} List of charities", p["title"])), reverse=True)
    # the newest year is still filling up, so take the newest two and keep each charity's latest return
    for k, (y, _, p) in enumerate(ys[:2]):
        for r in p["resources"]:
            m = re.search(r"/(directors|ident|financial_d_and_schedule_6|qualified_donees)_\d{4}", r["url"])
            if m: grab(urllib.parse.urljoin("https://open.canada.ca/", r["url"]), f"ca_{m[1]}_{y}.csv")
    grab("https://www.elections.ca/fin/oda/od_cntrbtn_audt_e.zip", "ca_gifts.zip")
    grab("https://open.canada.ca/data/dataset/d8f85d91-7dec-4fd1-8055-483b77225d8b/resource/fac950c0-00d5-4ec1-a4d3-9cbebf98a305/download/contracts.csv", "ca_contracts.csv")
    grab("https://www.ourcommons.ca/Members/en/search/xml", "ca_mps.xml"); grab("https://www.ourcommons.ca/Members/en/ministries/xml", "ca_ministers.xml")
def uk():
    y = NOW.tm_year; grab(f"https://search.electoralcommission.org.uk/api/csv/Donations?start=0&rows=2&query=&sort=AcceptedDate&order=desc&et=pp&et=ppm&et=tp&et=perpar&et=rd&date=Accepted&from={y - 1}-01-01&to={y}-12-31&prePoll=false&postPoll=true&register=gb&register=ni&register=none", "uk_gifts.csv")
    out = []
    for h in (1, 2):
        n = 0
        while True:
            r = J(f"https://members-api.parliament.uk/api/Members/Search?House={h}&IsCurrentMember=true&skip={n}&take=20"); out += [[h, v["id"], v["nameDisplayAs"], (v.get("latestParty") or {}).get("name", ""), (v.get("latestHouseMembership") or {}).get("membershipFrom", ""), v.get("gender", "")] for v in (x["value"] for x in r["items"])]; n += len(r["items"])
            if not r["items"] or n >= r["totalResults"]: break
    save("uk_members.json", out); save("uk_posts.json", J("https://members-api.parliament.uk/api/Posts/GovernmentPosts"))
def congress():
    grab("https://clerk.house.gov/xml/lists/MemberData.xml", "house.xml"); grab("https://www.senate.gov/general/contact_information/senators_cfm.xml", "senate.xml")
    grab("https://unitedstates.github.io/congress-legislators/legislators-current.json", "legislators.json"); grab("https://unitedstates.github.io/congress-legislators/executive.json", "executive.json")
def arms():
    page = ask("https://www.sipri.org/databases/armsindustry").decode(); grab(re.search(r'https://www\.sipri\.org/sites/default/files/SIPRI-Top-100[^"]+\.xlsx', page)[0], "sipri.xlsx")

def wd(q):
    """Wikidata sometimes allows one question a minute, so ask few, slowly, and wait as long as it says."""
    for k in range(4):
        time.sleep(65)
        try:
            with urllib.request.urlopen(urllib.request.Request("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": q, "format": "json"}).encode(), {"User-Agent": UA, "Accept": "application/sparql-results+json"}), timeout=120) as r: return [{n: v["value"].rsplit("/entity/", 1)[-1] for n, v in x.items()} for x in json.loads(r.read())["results"]["bindings"]]
        except urllib.error.HTTPError as e: time.sleep(int(e.headers.get("Retry-After") or 60))
        except Exception: pass
    raise RuntimeError("Wikidata did not answer")
def agencies():
    L = 'SERVICE wikibase:label { bd:serviceParam wikibase:language "en,mul,fr,de,es". }'
    A = wd(f"SELECT DISTINCT ?a ?aLabel ?c ?cLabel WHERE {{ ?a wdt:P31/wdt:P279* wd:Q47913; wdt:P17 ?c. FILTER NOT EXISTS {{ ?a wdt:P576 [] }} FILTER NOT EXISTS {{ ?c wdt:P576 [] }} {L} }}")
    v = " ".join("wd:" + i for i in sorted({r["a"] for r in A}))      # heads whose term has no end date, and who are alive
    save("wd_intel.json", {"a": A, "h": wd(f"SELECT DISTINCT ?a ?p ?pLabel ?from WHERE {{ VALUES ?a {{ {v} }} VALUES (?q ?v) {{ (p:P1037 ps:P1037) (p:P488 ps:P488) (p:P169 ps:P169) }} ?a ?q ?s. ?s ?v ?p. FILTER NOT EXISTS {{ ?s pq:P582 [] }} FILTER NOT EXISTS {{ ?p wdt:P570 [] }} OPTIONAL {{ ?s pq:P580 ?from }} {L} }}")})
    save("wd_heads.json", wd(f"""SELECT DISTINCT ?c ?cLabel ?role ?p ?pLabel ?from WHERE {{ ?c wdt:P31 wd:Q3624078. VALUES (?q ?v ?role) {{ (p:P35 ps:P35 "head of state") (p:P6 ps:P6 "head of government") }} ?c ?q ?s. ?s ?v ?p. FILTER NOT EXISTS {{ ?s pq:P582 [] }} FILTER NOT EXISTS {{ ?p wdt:P570 [] }} OPTIONAL {{ ?s pq:P580 ?from }} {L} }}"""))

U = "https://api.usaspending.gov/api/v2/"
def spending():
    span = [{"start_date": f"{FY - 1}-10-01", "end_date": f"{FY}-09-30"}]; ag = sorted(J(U + "references/toptier_agencies/")["results"], key=lambda a: -a["obligated_amount"]); rows = []
    dod = J(U + "agency/097/sub_agency/?fiscal_year=%d&limit=100" % FY)["results"]; jobs = []
    for a in ag[:45]: jobs += [("toptier", a["agency_name"], a["agency_name"], k, c) for k, c in (("contract", ["A", "B", "C", "D"]), ("grant", ["02", "03", "04", "05"]))]
    jobs += [("subtier", s["name"], "Department of Defense", "contract", ["A", "B", "C", "D"]) for s in dod]
    def run(j):
        tier, name, top, kind, codes = j; out = []
        for pg in range(1, 6 if top == "Department of Defense" else 4):
            f = {"type": "awarding", "tier": tier, "name": name}
            if tier == "subtier": f["toptier_name"] = top
            r = J(U + "search/spending_by_category/recipient/", {"filters": {"agencies": [f], "time_period": prev if years.get((name, kind), [FY])[0] < FY else span, "award_type_codes": codes}, "limit": 100, "page": pg}); out += [[tier, name, top, kind, x["recipient_id"], x["name"], x["uei"], x["amount"]] for x in r["results"]]
            if not r["page_metadata"]["hasNext"]: break
        return out
    # some agencies post late: if a year is under a third of the one before, use the one before, and say so
    prev = [{"start_date": f"{FY - 2}-10-01", "end_date": f"{FY - 1}-09-30"}]; years = {}
    def total(name, codes, per): return sum(x["aggregated_amount"] or 0 for x in J(U + "search/spending_over_time/", {"group": "fiscal_year", "filters": {"agencies": [{"type": "awarding", "tier": "toptier", "name": name}], "time_period": per, "award_type_codes": codes}})["results"])
    def pickyear(j):
        a, b = total(j[1], j[4], span), total(j[1], j[4], prev); return (j[1], j[3]), [FY if a >= b / 3 else FY - 1, a, b]
    with cf.ThreadPoolExecutor(6) as ex: years = dict(ex.map(pickyear, [j for j in jobs if j[0] == "toptier"]))
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(run, jobs): rows += r
    save("us_spend.json", {"fy": FY, "years": [[*k, *v] for k, v in years.items()], "agencies": [[a["agency_name"], a["abbreviation"], a["toptier_code"], a["obligated_amount"], a["budget_authority_amount"]] for a in ag], "rows": rows})
    if fresh("us_execs.json") and fresh("us_parents.json"): return
    # who owns each recipient, straight from its own registration
    tot = {}
    for r in rows:
        if r[4] and r[0] == "toptier": tot[r[4]] = tot.get(r[4], 0) + r[7]
    ids = sorted(tot, key=lambda k: -tot[k])[:3500]
    def who(i):
        try: d = J(U + f"recipient/{i}/")
        except Exception: return i, None
        l = d.get("location") or {}; return i, [d["name"], d.get("uei"), d.get("parent_name"), d.get("parent_uei"), d.get("parent_id"), (d.get("business_types") or [])[:12], l.get("state_code"), l.get("country_name")]
    with cf.ThreadPoolExecutor(8) as ex: par = dict(ex.map(who, ids))
    save("us_parents.json", {k: v for k, v in par.items() if v})
    # the five best-paid executives, which contractors have to report on large awards
    corp = [i for i in ids if par.get(i) and tot[i] >= 4e7][:900]
    def top5(i):
        try:
            v = par[i]; r = J(U + "search/spending_by_award/", {"filters": {"recipient_search_text": [v[1]], "time_period": span, "award_type_codes": ["A", "B", "C", "D"]}, "fields": ["Award ID", "Award Amount", "Recipient Name"], "limit": 3, "sort": "Award Amount", "order": "desc"})
            for x in r["results"]:
                a = J(U + "awards/" + urllib.parse.quote(x["generated_internal_id"]) + "/"); o = [[p["name"], p["amount"]] for p in (a.get("executive_details") or {}).get("officers", []) if p.get("name")]
                if o: return i, {"o": o, "award": x["generated_internal_id"], "date": a.get("date_signed")}
        except Exception: pass
        return i, None
    with cf.ThreadPoolExecutor(8) as ex: save("us_execs.json", {k: v for k, v in ex.map(top5, corp) if v})

def lobby_names():
    """The biggest contractors, arms makers and PACs, plus a few tech firms: what lobbying() will ask about."""
    import collections, openpyxl; from moneyflows_names import key, HAND
    S, P = (json.loads((RAW / f).read_text()) for f in ("us_spend.json", "us_parents.json")); t = collections.Counter(); hand = {b.upper() for _, b in HAND}; pac = collections.Counter()
    LONG = {"L3HARRIS TECHNOLOGIES": "L3Harris", "THE CIGNA GROUP": "Cigna", "GE AEROSPACE": "General Electric", "HII": "Huntington Ingalls", "SPACEX": "Space Exploration Technologies", "UPS": "United Parcel Service", "CGI": "CGI Federal", "SAIC": "Science Applications International", "RTX": "RTX Corporation", "IBM": "International Business Machines", "KBR": "KBR", "V2X": "V2X"}
    for r in S["rows"]:
        if r[0] == "toptier" and r[3] == "contract" and r[4] in P: q = P[r[4]]; k = key(q[0]); t[k if k in hand else key(q[2] or q[0])] += r[7]
    wb = openpyxl.load_workbook(RAW / "sipri.xlsx", read_only=True); arms = [key(r[2]) for r in wb[max(s for s in wb.sheetnames if s.isdigit())].iter_rows(min_row=5, values_only=True) if r[2] and r[4] not in ("China", "Russia")]
    rows = lambda z, m: csv.reader(io.TextIOWrapper(zipfile.ZipFile(RAW / z).open(m), "latin1"), delimiter="|", quoting=3)
    for r in rows("pas2.zip", "itpas2.txt"):
        if r[5] == "24K": pac[r[0]] += float(r[14] or 0)
    cm = {r[0]: r for r in rows("cm.zip", "cm.txt")}
    l = [k for k, _ in t.most_common(130)] + arms + [key(cm[k][13]) for k, _ in pac.most_common(150) if k in cm and cm[k][13] not in ("", "NONE") and cm[k][12] in "CTLMWV"] + ["PALANTIR TECHNOLOGIES", "ANDURIL INDUSTRIES", "AMAZON", "GOOGLE", "META", "MICROSOFT", "PFIZER", "OPENAI", "ANTHROPIC", "NVIDIA", "APPLE", "EXXON MOBIL", "CHAMBER OF COMMERCE OF THE U"]
    save("lobby_names.json", list(dict.fromkeys(LONG.get(n, n.title()) for n in l if len(LONG.get(n, n)) > 2)))

def lobbying():
    """The Senate's database allows 15 questions a minute without a key, so ask only about the names in lobby_names.json."""
    names = json.loads((RAW / "lobby_names.json").read_text()); f = RAW / "us_lobby.json"; got = json.loads(f.read_text()) if f.exists() else {}; y = NOW.tm_year if NOW.tm_mon > 4 else NOW.tm_year - 1; missed = 0
    for q in names:
        if q in got: continue
        out, u = [], "https://lda.gov/api/v1/filings/?" + urllib.parse.urlencode({"client_name": q, "filing_year": y, "page_size": 25})
        try:
          while u and len(out) < 250:
              r = J(u); u = r["next"]
              for x in r["results"]: out.append({"t": x["filing_type"], "per": x["filing_period"], "at": x["dt_posted"], "in": x["income"], "ex": x["expenses"], "reg": x["registrant"]["name"], "cl": x["client"]["name"], "url": x["filing_document_url"], "i": sorted({a["general_issue_code_display"] for a in x["lobbying_activities"]}), "l": [[" ".join(filter(None, (l["lobbyist"]["first_name"], l["lobbyist"]["last_name"]))), l["covered_position"]] for a in x["lobbying_activities"] for l in a["lobbyists"]], "g": sorted({g["name"] for a in x["lobbying_activities"] for g in a["government_entities"]})})
        except Exception as e:
            missed += 1; print("no answer for", q, repr(e)[:80], flush=True)
            if missed > 8: raise
            continue
        got[q] = out; f.write_text(json.dumps(got))
    print("lobbying", len(got), sum(map(len, got.values())), flush=True)

# ---- foreign money and influence, votes, share trading ----
def foreign():
    """Who is registered in Washington to work for whom abroad, and which countries pay US universities."""
    for n in ("ForeignPrincipals", "RegistrantDocs", "Registrants"): grab(f"https://efile.fara.gov/bulk/zip/FARA_All_{n}.csv.zip", f"fara_{n}.zip")
    root = "https://www.foreignfundinghighered.gov"; js = ask(root + re.search(r'src="(/assets/[^"]+\.js)"', ask(root).decode())[1]).decode("utf8", "replace")
    fs = re.findall(r"/prior_data/Section117PublicRecordscompletethrough(\d\d)-(\d\d)-(\d{2,4})\.xlsx", js); m, d, y = max(fs, key=lambda q: (q[2][-2:], q[0], q[1])); grab(f"{root}/prior_data/Section117PublicRecordscompletethrough{m}-{d}-{y}.xlsx", "us_universities.xlsx"); (RAW / "us_universities.txt").write_text(f"20{y[-2:]}-{m}-{d}")
# the laws that paid for the agencies: name, public law, Senate roll call (session, number), House roll call (year, number)
LAWS = [["Consolidated Appropriations Act, 2026", "119-75", 2, 20, 2026, 53], ["Commerce, Justice, Science, Energy and Interior funding, 2026", "", 2, 11, 2026, 7], ["Continuing Appropriations Act, 2026", "119-37", 1, 618, 2025, 285], ["Full-Year Continuing Appropriations Act, 2025", "", 1, 133, 2025, 70]]
def votes():
    lis = {l["id"].get("lis"): l["id"]["bioguide"] for l in json.loads((RAW / "legislators.json").read_text())}; out = []
    for n, pl, ses, sn, yr, hn in LAWS:
        r = ET.fromstring(ask(f"https://www.senate.gov/legislative/LIS/roll_call_votes/vote119{ses}/vote_119_{ses}_{sn:05d}.xml")); v = {}
        for m in r.iter("member"): v[lis.get(m.findtext("lis_member_id")) or m.findtext("member_full")] = [m.findtext("vote_cast"), m.findtext("member_full")]
        h = ET.fromstring(ask(f"https://clerk.house.gov/evs/{yr}/roll{hn:03d}.xml")); w = {}
        for m in h.iter("recorded-vote"): l = m.find("legislator"); w[l.get("name-id")] = [m.findtext("vote"), f"{l.text} ({l.get('party')}-{l.get('state')})"]
        out.append({"n": n, "pl": pl, "senate": v, "house": w, "sd": r.findtext("vote_date"), "hd": h.findtext("vote-metadata/action-date"), "su": f"https://www.senate.gov/legislative/LIS/roll_call_votes/vote119{ses}/vote_119_{ses}_{sn:05d}.htm", "hu": f"https://clerk.house.gov/Votes/{yr}{hn}", "bill": r.findtext("document/document_name")})
    save("us_votes.json", out)
def trades():
    """House members' own reports of buying and selling shares."""
    f = RAW / "us_trades.json"; got = json.loads(f.read_text()) if f.exists() else {}; y = NOW.tm_year; todo = []
    for yr in (y - 1, y):
        z = zipfile.ZipFile(io.BytesIO(ask(f"https://disclosures-clerk.house.gov/public_disc/financial-pdfs/{yr}FD.zip")))
        for r in csv.DictReader(io.TextIOWrapper(z.open(f"{yr}FD.txt"), "utf-8-sig"), delimiter="\t"):
            if r["FilingType"] == "P" and r["DocID"] not in got: todo.append((yr, r["DocID"], r["First"], r["Last"], r["StateDst"], r["FilingDate"]))
    LINE = re.compile(r"^(.*?)\s+(P|S|S \(partial\)|E)\s+(\d\d/\d\d/\d{4})\s+\d\d/\d\d/\d{4}\s+\$([\d,]+)")
    def one_(t):
        yr, i, a, b, st, d = t
        try: pdf = ask(f"https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/{yr}/{i}.pdf")
        except Exception: return i, None
        L = subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True).stdout.decode("utf8", "replace").replace("\0", "").split("\n"); o = []
        for k, l in enumerate(L):
            m = LINE.match(l)
            if not m: continue
            name = re.sub(r"^\s*(SP|JT|DC)?\s+", "", m[1]); own = (re.match(r"\s*(SP|JT|DC)\b", m[1]) or ["", ""])[1]
            for q in L[k + 1:k + 4]:
                if re.search(r"\[[A-Z]{2}\]", name) or not q.strip() or re.match(r"\s*[A-Z]\s+[A-Z]?\s*:", q) or LINE.match(q): break
                name += " " + re.sub(r"\s{3,}.*", "", q.strip())
            o.append([re.sub(r"\s+", " ", name).strip(), m[2][0], m[3], int(m[4].replace(",", "")), own])
        return i, {"y": yr, "n": f"{a} {b}", "st": st, "d": d, "t": o, "scan": not any(x.strip() for x in L)}
    with cf.ThreadPoolExecutor(5) as ex: got.update({i: v for i, v in ex.map(one_, todo) if v})
    save("us_trades.json", got)
def senate():
    """Senators' own reports of buying and selling shares. Andre accepted the site's terms on 30 December 2026: no unlawful, commercial (news excepted), credit-rating or fundraising use."""
    import http.cookiejar
    root = "https://efdsearch.senate.gov/search/"; jar = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)); op.addheaders = [("User-Agent", UA)]
    def go(u, d=None, h={}):
        for k in range(4):
            time.sleep(1)
            try:
                with op.open(urllib.request.Request(u, urllib.parse.urlencode(d).encode() if d is not None else None, {"Referer": root + ("home/" if "home" in u else ""), **h}), timeout=60) as r: return r.read().decode("utf8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 404): raise
                time.sleep(15 * (k + 1))
        raise RuntimeError("the Senate site did not answer")
    page = go(root + "home/"); go(root + "home/", {"prohibition_agreement": "1", "csrfmiddlewaretoken": re.search(r'name="csrfmiddlewaretoken" value="([^"]+)', page)[1]})
    tok = next(c.value for c in jar if c.name == "csrftoken"); f = RAW / "us_senate_trades.json"; got = json.loads(f.read_text()) if f.exists() else {}; at, rows = 0, []
    while True:
        r = json.loads(go(root + "report/data/", {"start": at, "length": 100, "report_types": "[11]", "filer_types": "[1]", "submitted_start_date": f"01/01/{NOW.tm_year - 1} 00:00:00", "submitted_end_date": "", "candidate_state": "", "senator_state": "", "office_id": "", "first_name": "", "last_name": "", "csrfmiddlewaretoken": tok}, {"X-CSRFToken": tok})); rows += r["data"]; at += 100
        if at >= r["recordsTotal"] or not r["data"]: break
    text = lambda h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()
    for first, last, _, link, d in rows:
        u = re.search(r'href="(/search/view/(ptr|paper)/([^/"]+)/)"', link)
        if not u or u[3] in got: continue
        o = {"n": f"{first} {last}".strip(), "d": d, "k": u[2], "t": []}
        if u[2] == "ptr":
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", go("https://efdsearch.senate.gov" + u[1]), re.S):
                c = [text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                if len(c) >= 8 and re.fullmatch(r"\d\d/\d\d/\d{4}", c[1]): m = re.search(r"\$([\d,]+)", c[7]); o["t"].append([c[4], c[3], c[5], c[6], c[1], int(m[1].replace(",", "")) if m else 0, c[2]])
        got[u[3]] = o
    save("us_senate_trades.json", got)
def sec():
    """What big fund managers own, and who runs listed companies. The SEC wants a contact address on every request: set SEC_CONTACT, and without it this part is skipped."""
    import collections, os
    me = os.environ.get("SEC_CONTACT", "").strip()
    if not me: print("sec skipped: SEC_CONTACT is not set", flush=True); return
    def go(u, to=None):
        time.sleep(.5); q = urllib.request.Request(u, headers={"User-Agent": "Money Flows research " + me})
        with urllib.request.urlopen(q, timeout=300) as a:
            if not to: return a.read().decode("utf8", "replace")
            with open(to, "wb") as w:
                while b := a.read(1 << 20): w.write(b)
    zips = lambda page: ["https://www.sec.gov" + h if h.startswith("/") else h for h in dict.fromkeys(re.findall(r'href="([^"]+\.zip)"', go(page)))]
    rows = lambda z, n: csv.DictReader(io.TextIOWrapper(z.open(next(x for x in z.namelist() if x.upper().endswith(n))), "utf8", errors="replace"), delimiter="\t")
    go(zips("https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets")[0], RAW / "sec13f.zip"); hold13f(zipfile.ZipFile(RAW / "sec13f.zip"), rows)
    who_ = {}
    for u in zips("https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets")[:4]: go(u, RAW / "sec345.zip"); insiders(zipfile.ZipFile(RAW / "sec345.zip"), rows, who_)
    save("sec_insiders.json", {k: list(v.values()) for k, v in who_.items()})
def hold13f(z, rows):
    import collections
    sub = {r["ACCESSION_NUMBER"]: r["PERIODOFREPORT"] for r in rows(z, "SUBMISSION.TSV") if r["SUBMISSIONTYPE"] == "13F-HR"}; last = collections.Counter(sub.values()).most_common(1)[0][0]
    man = {r["ACCESSION_NUMBER"]: r["FILINGMANAGER_NAME"] for r in rows(z, "COVERPAGE.TSV") if sub.get(r["ACCESSION_NUMBER"]) == last}; v, names = collections.Counter(), {}
    for r in rows(z, "INFOTABLE.TSV"):
        if r["ACCESSION_NUMBER"] in man and not (r.get("PUTCALL") or "").strip(): k = (r["ACCESSION_NUMBER"], r["CUSIP"][:6]); v[k] += float(r["VALUE"] or 0); names.setdefault(k[1], r["NAMEOFISSUER"])
    save("sec_holdings.json", {"period": last, "rows": [[man[a], a, names[c], c, round(x)] for (a, c), x in v.items() if x >= 5e8]})
def insiders(z, rows, out):
    sub = {r["ACCESSION_NUMBER"]: (r["ISSUERNAME"], r["ISSUERCIK"], r["FILING_DATE"]) for r in rows(z, "SUBMISSION.TSV")}
    for r in rows(z, "REPORTINGOWNER.TSV"):
        s_ = sub.get(r["ACCESSION_NUMBER"]); rel = r.get("RPTOWNER_RELATIONSHIP") or ""
        if s_ and ("Officer" in rel or "Director" in rel): out.setdefault(s_[0] + "|" + s_[1], {}).setdefault(r["RPTOWNERCIK"], [r["RPTOWNERNAME"], (r.get("RPTOWNER_TITLE") or "").strip() or ("Director" if "Director" in rel else "Officer"), s_[2]])
def worldbank():
    U_ = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?datasetId=DS00005&resourceId=RS00005&type=json&top=1000&skip="; n = J(U_ + "0")["count"]; keep_ = ("borrower_country", "supplier", "supplier_country", "supplier_contract_amount_usd", "fiscal_year", "wb_contract_number", "supplier_id", "project_name")
    with cf.ThreadPoolExecutor(4) as ex: out = [[r.get(k) for k in keep_] for l in ex.map(lambda s: J(U_ + str(s), t=180)["data"], range(0, n, 1000)) for r in l if (r.get("fiscal_year") or 0) >= NOW.tm_year - 6]
    save("worldbank.json", out)
def eulobby(): grab("https://transparency-register.europa.eu/odplastorganisationxml_en", "eu_register.xml")
def codes():
    for i in (1, 2, 3, 4): grab(f"https://www.irs.gov/pub/irs-soi/eo{i}.csv", f"eo{i}.csv")

if __name__ == "__main__":
    bad = 0
    for p in sys.argv[2:] or ["fec", "irs", "canada", "uk", "congress", "arms", "agencies", "spending", "codes", "foreign", "votes", "trades", "senate", "sec", "worldbank", "eulobby", "lobby_names", "lobbying"]:
        t = time.time()
        try: globals()[p](); print("ok", p, round(time.time() - t), "s", flush=True)
        except Exception as e: bad = 1; print("MISSED", p, repr(e)[:300], flush=True)
    if bad: print('::warning::some sources did not answer, see MISSED above')      # the builder stops by itself if a file it needs is not there
