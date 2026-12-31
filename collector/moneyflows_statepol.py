"""Who pays for state politics: donations to state candidates, parties, PACs and ballot campaigns, from each state's own election office.

python moneyflows_statepol.py RAW OUT [STATE ...]     downloads, then writes OUT/p/XX.json, one state at a time
python moneyflows_statepol.py RAW OUT all             joins the states into OUT/statepol.json

Every state files in its own format. Each reader below yields (recipient, kind, donor, is_person, amount, year, home), where kind is c candidate, p party,
b ballot measure, a other committee. Gifts under $200 count in the totals only. Old versions of amended reports are left out where the state marks them.
A state is here only if it publishes a file a program may download."""
import collections, csv, datetime, html, io, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, zipfile
from moneyflows_names import key

csv.field_size_limit(10 ** 9)
Y0, Y1 = 2019, datetime.date.today().year; YEARS = range(Y0, Y1 + 1); UA = {"User-Agent": "Mozilla/5.0"}
SRC = {"CA": ["California", "Cal-Access", "https://www.sos.ca.gov/campaign-lobbying/cal-access-resources/raw-data-campaign-finance-and-lobbying-activity"], "TX": ["Texas", "Texas Ethics Commission", "https://www.ethics.state.tx.us/search/cf/"], "NY": ["New York", "New York State Board of Elections", "https://data.ny.gov/d/e9ss-239a"],
       "FL": ["Florida", "Florida Division of Elections", "https://dos.elections.myflorida.com/campaign-finance/contributions/"], "PA": ["Pennsylvania", "Pennsylvania Department of State", "https://www.pa.gov/agencies/dos/resources/voting-and-elections-resources/campaign-finance-data.html"], "IL": ["Illinois", "Illinois State Board of Elections", "https://elections.il.gov/campaigndisclosuredatafiles/"],
       "WA": ["Washington", "Washington Public Disclosure Commission", "https://data.wa.gov/d/kv7h-kjye"], "CO": ["Colorado", "Colorado TRACER", "https://tracer.sos.colorado.gov/PublicSite/DataDownload.aspx"], "HI": ["Hawaii", "Hawaii Campaign Spending Commission", "https://hicscdata.hawaii.gov/d/jexd-xbcg"], "CT": ["Connecticut", "Connecticut eCRIS", "https://seec.ct.gov/Portal/eCRIS/eCRISlanding"],
       "MA": ["Massachusetts", "Massachusetts OCPF", "https://www.ocpf.us/Data"], "MN": ["Minnesota", "Minnesota Campaign Finance Board", "https://cfb.mn.gov/reports-and-data/self-help/data-downloads/campaign-finance/"], "OK": ["Oklahoma", "Oklahoma Ethics Commission", "https://guardian.ok.gov/PublicSite/DataDownload.aspx"], "IN": ["Indiana", "Indiana Election Division", "https://campaignfinance.in.gov/PublicSite/Reporting/DataDownload.aspx"]}
# checked by hand: the filing has a slip in it
TYPO = {("IL", 30041087)}      # 23 Dec 2026, PepsiCo to Friends of Robert Rita. Its other gifts in the state run from $170 to $5,000
NOTE = {"IL": "Left out: a filing from December 2026 that says PepsiCo gave $30,041,087 to Friends of Robert Rita. PepsiCo’s other gifts there are $5,000 or less, so it is almost surely a typing error.", "FL": "Florida is read for gifts of $1,000 or more only.", "CT": "Connecticut starts in 2023.", "HI": "Hawaii covers candidates only.", "MN": "Minnesota lists gifts over $200 only."}


def fetch(url, path=None, data=None):
    if path and os.path.exists(path) and os.path.getsize(path) > 300: return path
    for k in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=400)
            if not path: return r.read()
            with open(path + ".part", "wb") as f:
                while b := r.read(1 << 20): f.write(b)
            os.replace(path + ".part", path); return path
        except Exception as e:
            if k == 3: raise
            time.sleep(6 * (k + 1))


def num(s):
    """An amount, or 0 if it isn't one. Shifted columns put dates like 20250731 where the money should be."""
    t = re.sub(r"[$,\s]", "", s or "")
    if not re.fullmatch(r"-?\d*\.?\d*", t) or t in ("", ".", "-") or re.fullmatch(r"20[12]\d(0[1-9]|1[0-2])([0-2]\d|3[01])(\.0+)?", t): return 0.0
    return float(t)
def member(z, part): return [n for n in z.namelist() if re.search(part, n)][0]
def rows(path, part=".", sep=",", enc="latin1", quote=True):
    if path.endswith(".zip"): z = zipfile.ZipFile(path); f = io.TextIOWrapper(z.open(member(z, part)), encoding=enc, errors="replace", newline="")
    else: f = open(path, encoding=enc, errors="replace", newline="")
    return csv.DictReader((l.replace("\0", "") for l in f), delimiter=sep, quoting=csv.QUOTE_MINIMAL if quote else csv.QUOTE_NONE)
def yr(s):
    m = re.search(r"(20[12]\d)", s or ""); return int(m[1]) if m else 0
def kind(t): t = (t or "").lower(); return "b" if re.search("ballot|issue|measure|referend|initiative", t) else "p" if "party" in t or "caucus" in t or "central comm" in t else "c" if "candidate" in t or "officeholder" in t else "a"


def soda(host, id_, **q):
    out, off = [], 0
    while True:
        j = json.loads(fetch(f"https://{host}/resource/{id_}.json?" + urllib.parse.urlencode({**{"$" + k: v for k, v in q.items()}, "$limit": 50000, "$offset": off}))); out += j; off += 50000
        if len(j) < 50000: return out


def CA(raw):
    p = fetch("https://campaignfinance.cdn.sos.ca.gov/dbwebexport.zip", raw + "/ca.zip"); F, top = {}, {}
    for r in rows(p, r"/CVR_CAMPAIGN_DISCLOSURE_CD\.TSV", "\t", quote=False):
        if r["FORM_TYPE"] not in ("F460", "F450", "F461") or yr(r["RPT_DATE"]) and yr(r["RPT_DATE"]) < Y0: continue
        f, a = r["FILING_ID"], int(r["AMEND_ID"] or 0); top[f] = max(top.get(f, 0), a); cand = " ".join(x for x in (r["CAND_NAMF"], r["CAND_NAML"]) if x)
        F[f, a] = (" ".join(x for x in (r["FILER_NAMF"], r["FILER_NAML"]) if x), "b" if r["BAL_NAME"] or r["CMTTE_TYPE"] in "BP" and r["CMTTE_TYPE"] and r["BAL_NUM"] else "c" if cand and (r["CONTROL_YN"] == "Y" or r["CMTTE_TYPE"] in ("C",)) else "p" if re.search(r"\bparty\b|central committee", r["FILER_NAML"], re.I) else "a")
    z = zipfile.ZipFile(p); f = z.open(member(z, r"/RCPT_CD\.TSV")); H = {h: i for i, h in enumerate(f.readline().decode("latin1").rstrip("\r\n").split("\t"))}; g = lambda r, k: r[H[k]] if H[k] < len(r) else ""
    for l in f:
        r = l.decode("latin1").rstrip("\r\n").split("\t")
        if len(r) < 21 or r[4] not in ("A", "C"): continue
        w = F.get((r[0], int(r[1]) if r[1].isdigit() else 0))
        if not w or top[r[0]] != int(r[1] or 0) or g(r, "MEMO_CODE"): continue
        try: a = num(r[H["AMOUNT"]])
        except ValueError: continue
        yield w[0], w[1], " ".join(x for x in (r[8], r[7]) if x), r[6] == "IND" or bool(r[8]), a, yr(r[18]), r[12]


def TX(raw):
    z = zipfile.ZipFile(fetch("https://prd.tecprd.ethicsefile.com/public/cf/public/TEC_CF_CSV.zip", raw + "/tx.zip")); want = re.compile(rb",20(?:19|2\d)\d{4},[\d.]+,")
    H = None; K = {"COH": "c", "JCOH": "c", "CEC": "p", "MCEC": "p", "PTYCORP": "p", "SCC": "c", "SPK": "c", "CAND": "c"}
    for n in z.namelist():
        if not re.match(r"contribs_\d+\.csv", n): continue
        f = z.open(n); H = H or {h: i for i, h in enumerate(f.readline().decode().strip().split(","))}
        for l in f:
            if not want.search(l): continue
            r = next(csv.reader([l.decode("utf8", "replace")]))
            if len(r) < 25 or r[H["infoOnlyFlag"]] == "Y": continue
            per = r[H["contributorPersentTypeCd"]] == "INDIVIDUAL"; n_ = f'{r[H["contributorNameFirst"]]} {r[H["contributorNameLast"]]}' if per else r[H["contributorNameOrganization"]]; w = re.sub(r"\s*\((Mr|Ms|Mrs|The Honorable|Dr|Hon)[^)]*\)", "", r[H["filerName"]])
            k_ = K.get(r[H["filerTypeCd"]], "a"); yield flip(re.sub(r"\s+(II|III|IV|Jr\.?|Sr\.?)(?=,)", "", w)) if k_ == "c" else w, k_, n_, per, num(r[H["contributionAmount"]]), yr(r[H["contributionDt"]]), r[H["contributorStreetStateCd"]]


def NY(raw):
    for y in YEARS:
        w = f"filing_sched_abbrev in('A','B','C','D','G') and sched_date between '{y}-01-01T00:00:00' and '{y}-12-31T23:59:59'"
        for r in soda("data.ny.gov", "e9ss-239a", select="cand_comm_name,flng_ent_name,flng_ent_first_name,flng_ent_last_name,filing_sched_abbrev,flng_ent_state,sum(org_amt) as v", where=w, group="cand_comm_name,flng_ent_name,flng_ent_first_name,flng_ent_last_name,filing_sched_abbrev,flng_ent_state", having="sum(org_amt)>=200", order="cand_comm_name,flng_ent_name,flng_ent_first_name,flng_ent_last_name,filing_sched_abbrev,flng_ent_state"):
            per = bool(r.get("flng_ent_last_name")); n = f'{r.get("flng_ent_first_name", "")} {r.get("flng_ent_last_name", "")}' if per else r.get("flng_ent_name", ""); c = r.get("cand_comm_name", "")
            yield c, "p" if re.search(r"\b(democratic|republican|conservative|working families|party)\b.*\b(comm|party|conference|assembly campaign|senate campaign)|DACC|DSCC|NYSDSCC|housekeeping", c, re.I) else "c" if re.search(r"\bfor\b|friends of|\b(elect|citizens|people)\b", c, re.I) else "a", n, per, float(r["v"]), y, r.get("flng_ent_state", "")
        s = soda("data.ny.gov", "e9ss-239a", select="sum(org_amt) as v,count(*) as n", where=w); yield None, y, float(s[0].get("v") or 0), int(s[0]["n"]), 0, 0, 0


def WA(raw):
    for y in YEARS:
        w = f"receipt_date between '{y}-01-01T00:00:00' and '{y}-12-31T23:59:59'"; q = "filer_name,type,contributor_name,contributor_category,contributor_state"
        for r in soda("data.wa.gov", "kv7h-kjye", select=q + ",sum(amount) as v", where=w, group=q, having="sum(amount)>=200", order=q): yield r.get("filer_name", ""), "c" if r.get("type") == "Candidate" else "p" if re.search(r"\b(democrat|republican).*(party|central|caucus|committee)", r.get("filer_name", ""), re.I) else "b" if re.search(r"\bI-?\d{3,4}\b|\b(yes|no) on\b|initiative", r.get("filer_name", ""), re.I) else "a", r.get("contributor_name", ""), r.get("contributor_category") == "Individual", float(r["v"]), y, r.get("contributor_state", "")
        s = soda("data.wa.gov", "kv7h-kjye", select="sum(amount) as v,count(*) as n", where=w); yield None, y, float(s[0].get("v") or 0), int(s[0]["n"]), 0, 0, 0


def HI(raw):
    for r in soda("hicscdata.hawaii.gov", "jexd-xbcg", select="candidate_name,contributor_type,contributor_name,amount,date,state", where=f"date>='{Y0}-01-01'", order=":id"): yield flip(r.get("candidate_name", "").strip("* ")), "c", (flip if r.get("contributor_type") in ("Individual", "Candidate", "Immediate Family") else str)(r.get("contributor_name", "")), r.get("contributor_type") in ("Individual", "Candidate", "Immediate Family"), float(r.get("amount") or 0), yr(r.get("date")), r.get("state", "")


def flip(n):
    m = re.match(r"^([^,]+),\s*(.+)$", n or ""); return f"{m[2]} {m[1]}" if m else n or ""


def FL(raw):
    for y in YEARS:
        for a, b in (("01/01", "03/31"), ("04/01", "06/30"), ("07/01", "08/31"), ("09/01", "10/15"), ("10/16", "12/31")):
            q = dict(election="All", search_on="1", CanFName="", CanLName="", CanNameSrch="2", office="All", cdistrict="", cgroup="", party="All", ComName="", ComNameSrch="2", committee="All", cfname="", clname="", namesearch="2", ccity="", cstate="", czipcode="", coccupation="", cdollar_minimum="1000", cdollar_maximum="", rowlimit="", csort1="AMT", csort2="CAN", cdatefrom=f"{a}/{y}", cdateto=f"{b}/{y}", queryformat="2", Submit="Submit")
            p = f"{raw}/fl{y}{a[:2]}{'' if y < Y1 else datetime.date.today().strftime('%V')}.txt"; new = not os.path.exists(p); fetch("https://dos.elections.myflorida.com/cgi-bin/contrib.exe", p, urllib.parse.urlencode(q).encode())
            if new: time.sleep(2)
            for r in rows(p, sep="\t", quote=False):
                if r.get("Typ") in ("LOA", "INT", "RCT", "REF", None): continue
                n = re.sub(r"\s+", " ", r["Contributor Name"] or "").strip(); org = bool(re.search(r"\b(inc|llc|corp\w*|co|company|pac|committee|party|fund|assoc\w*|friends|group|holdings|lp|llp|ltd|pa|pllc|union|bank|partners\w*|council|florida|political|insurance|services|health\w*|trust|usa|american?|action|enterprises|properties|industries|management|media|realtors?|club|for|of|the|floridians|freedom|victory|project|campaign|energy|capital|education|tribe|protect\w*|citizens|people|state|national|conservatives?|republicans?|democrats?|democratic|republican|first|future|solutions|systems|consulting|law|firm|foundation|society|international|medical|hospital|center|farms?|sugar|&)\b\.?", n, re.I)); per = not org and 1 < len(n.split()) < 5
                if per: a_ = n.split(); n = " ".join(a_[1:] + a_[:1])
                c = r["Candidate/Committee"]; t = re.search(r"\(([A-Z]+)\)\s*(?:\([A-Z]+\))?\s*$", c); base = re.sub(r"\s*\([A-Z]+\)", "", c).strip(); k = "p" if t and t[1] in ("PTY", "PAP") else "a" if t and t[1] in ("PAC", "CCE", "ECO", "CPC", "IXO") else "c"
                yield flip(base) if k == "c" else base, k, n, per, num(r["Amount"]), yr(r["Date"]), (re.search(r", ([A-Z]{2}) \d", r["City State Zip"] or "") or ["", ""])[1]


def PA(raw):
    for y in YEARS:
        p = fetch(f"https://www.pa.gov/content/dam/copapwp-pagov/en/dos/resources/voting-and-elections/campaign-finance/campaign-finance-data/{y}.zip", f"{raw}/pa{y}.zip"); F, last = {}, {}; low = lambda R: ({k.upper().strip(): v for k, v in r.items() if k} for r in R)
        for r in low(rows(p, r"(?i)filer")):
            i, f = r.get("CAMPAIGNFINANCEID") or r.get("REPORTID"), r["FILERID"]; F[i] = (f, r["CYCLE"]); q = (f, r["CYCLE"]); last[q] = max(last.get(q, 0), int(i or 0)); F["n", f] = (r["FILERNAME"].strip(), "c" if r["FILERTYPE"].strip() == "1" or r["OFFICE"].strip() else "p" if re.search(r"\b(dem|rep|democratic|republican)\b.*\b(com|comm|party|state)", r["FILERNAME"], re.I) else "a")
        for r in low(rows(p, r"(?i)contrib")):
            i = r.get("CAMPAIGNFINANCEID") or r.get("REPORTID"); q = F.get(i)
            if not q or last[q] != int(i or 0): continue
            w = F["n", q[0]]; n = (r["CONTRIBUTOR"] or "").strip()
            for k in "123":
                try: a = num(r["CONTAMT" + k])
                except ValueError: continue
                if a: yield w[0], w[1], n, (r["SECTION"] or "").startswith(("IB", "ID")) and not ORG.search(n), a, yr((r["CONTDATE" + k] or "")[:4]) or y, r["STATE"]


ORG = re.compile(r"\b(inc|llc|corp\w*|company|pac|committee|comm|party|fund|assoc\w*|friends|group|holdings|lp|llp|ltd|pllc|union|local|bank|partners\w*|council|political|insurance|services|trust|action|citizens|people|for|of|the|democratic|republican)\b|&", re.I)


def IL(raw):
    b = "https://elections.il.gov/campaigndisclosuredatafiles/"; C = {}
    for r in rows(fetch(b + "Committees.txt", raw + "/il_c.txt"), sep="\t", quote=False): C[r["ID"]] = (r["Name"], "p" if "Party" in (r["TypeOfCommittee"] or "") else "c" if "Candidate" in (r["TypeOfCommittee"] or "") else "b" if "Ballot" in (r["TypeOfCommittee"] or "") else "a")
    for r in rows(fetch(b + "Receipts.txt", raw + "/il_r.txt"), sep="\t", quote=False):
        y = yr(r["RcvDate"])
        if y < Y0 or r["Archived"] == "True" or (r["D2Part"] or "")[:1] not in "125" or r["CommitteeID"] not in C: continue
        yield *C[r["CommitteeID"]], " ".join(x for x in (r["FirstName"], r["LastOnlyName"]) if x), bool(r["FirstName"]), num(r["Amount"]), y, r["State"]


def year_files(raw, tag, url, enc="cp1252"):
    for y in YEARS:
        try: yield y, rows(fetch(url.format(y), f"{raw}/{tag}{y}.zip"), enc=enc)
        except Exception as e: print("::warning::", tag, y, repr(e)[:90])


def CO(raw):
    for y, R in year_files(raw, "co", "https://tracer.sos.colorado.gov/PublicSite/Docs/BulkDataDownloads/{}_ContributionData.csv.zip"):
        for r in R:
            if r["Amended"] == "Y" or not re.match("Mon|Non-Mon", r["ContributionType"] or ""): continue
            try: a = num(r["ContributionAmount"])
            except ValueError: continue
            k = kind(r["CommitteeType"]); yield (r["CandidateName"] and flip(r["CandidateName"].title()) if k == "c" else "") or r["CommitteeName"], k, " ".join(x for x in (r["FirstName"], r["LastName"]) if x), bool(r["FirstName"]) or r["ContributorType"] == "Individual", a, yr(r["ContributionDate"]) or y, r["State"]


def OK(raw):
    for y, R in year_files(raw, "ok", "https://guardian.ok.gov/PublicSite/Docs/BulkDataDownloads/{}_ContributionLoanExtract.csv.zip"):
        for r in R:
            if r["Amended"] == "Y" or r["Receipt Type"] not in ("Monetary", "In-Kind"): continue
            k = kind(r["Committee Type"]); yield (r["Candidate Name"].title() if k == "c" else "") or r["Committee Name"], k, " ".join(x for x in (r["First Name"], r["Last Name"]) if x), bool(r["First Name"]), num(r["Receipt Amount"]), y, r["State"]


def IN(raw):
    for y, R in year_files(raw, "in", "https://campaignfinance.in.gov/PublicSite/Docs/BulkDataDownloads/{}_ContributionData.csv.zip"):
        for r in R:
            if r["Amended"] == "1" or r["Type"] not in ("Direct", "In-Kind", "Unitemized"): continue
            k = kind(r["CommitteeType"]); per = r["ContributorType"] == "Individual"; yield (r["CandidateName"] if k == "c" else "") or r["Committee"], k, flip(r["Name"]) if per else r["Name"], per, num(r["Amount"]), yr(r["ContributionDate"]) or y, r["State"]


def CT(raw):
    b = "https://seec.ct.gov/ecrisreporting/Data/eCrisDownloads/exportdatafiles/Receipts"
    for u in ("2024ElectionYearCandidateExploratoryCommittees", "2026ElectionYearCandidateExploratoryCommittees", "2023CalendarYearPartyPACCommittees", "2024CalendarYearPartyPACCommittees", "2025CalendarYearPartyPACCommittees", "2026CalendarYearPartyPACCommittees"):
        try: p = fetch(b + u + ".csv", f"{raw}/ct{u[:8]}.csv")
        except Exception as e: print("::warning:: CT", u, repr(e)[:80]); continue
        for r in rows(p):
            if not re.search("Itemized Contributions|Personal Funds|Other Committees|In.Kind Contribution|Small Contrib|Contributions from", r["Receipt Type"] or ""): continue
            k = kind(r["Committee Type"]); cand = f'{r.get("Candidate First Name") or ""} {r.get("Candidate Last Name") or ""}'.strip(); per = "Individual" in r["Receipt Type"] or "Personal" in r["Receipt Type"]
            yield cand if k == "c" and cand else r["Committee"], k, r["Contributor Name"] or cand, per, num(r["Amount"]), yr(r["Transaction Date"]), (r["State"] or "").strip()


def MA(raw):
    for y in YEARS:
        try: p = fetch(f"https://ocpf2.blob.core.windows.net/downloads/data2/ocpf-{y}-reports.zip", f"{raw}/ma{y}.zip")
        except Exception as e: print("::warning:: MA", y, repr(e)[:80]); continue
        F = {}
        for r in rows(p, "reports.txt", "\t"):
            c = (r.get("OCPF_Full_Name") or "").strip(); m = next((r[k] for k in r if k and re.search("Committee_Name|OCPF_Committee|Comm_Name", k) and r[k]), ""); F[r["Report_ID"]] = (c or m, "p" if re.search(r"(democratic|republican|libertarian).*committee", c, re.I) else "c" if (r.get("OCPF_Candidate_Last_Name") or "").strip() else "b" if "BQ" in r["Report_Type_Description"] else "p" if re.search("state committee|town comm|city comm|ward", c + m, re.I) else "a", r["Report_Type_Description"])
        for r in rows(p, "items.txt", "\t"):
            t = r["Record_Type_ID"]
            if t not in ("201", "202", "203", "209", "210", "211", "220", "401", "402", "403", "405") or r["Report_ID"] not in F or "Late" in F[r["Report_ID"]][2]: continue
            w = F[r["Report_ID"]]; yield w[0], w[1], " ".join(x for x in (r["First_Name"], r["Name"]) if x) if t != "220" else "", bool(r["First_Name"]), num(r["Amount"]), yr(r["Date"]) or y, r["State"]


def MN(raw):
    for r in rows(fetch("https://cfb.mn.gov/reports-and-data/self-help/data-downloads/campaign-finance/?download=-2113865252", raw + "/mn.csv"), enc="utf8"):
        if r["Receipt type"] != "Contribution": continue
        k = {"PCC": "c", "PTU": "p"}.get(r["Recipient type"], "a"); per = r["Contrib type"] in ("Individual", "Self", "Lobbyist"); c = r["Recipient"]
        yield flip(re.sub(r"\s+(House|Senate|Gov|AG|Atty Gen|Sec of State|State Aud|Sup Court|App Court|Dist Court)?\s*Committee$", "", c)) if k == "c" else c, k, flip(r["Contributor"]) if per else r["Contributor"], per, num(r["Amount"]), int(r["Year"] or 0), "MN" if (r["Contrib zip"] or "")[:2] in ("55", "56") else ""


SKIP = re.compile(r"\b(act ?blue|win ?red|anedot|raise the money)\b|unitemi[sz]ed|non-?itemized|aggregated|small contributions|anonymous|^various|less than \$|^\W*$|under \$|miscellaneous|^total |other contributions|^non-?california contrib|^federal contributions|contributors? of", re.I)
tidy = lambda n: re.sub(r"\s+", " ", re.sub(r"[\"*]|\((?:in-?kind|r|d|mr|mrs|ms)\)|\bC/O\b.*", " ", re.sub(r"(?<=\w)\?(?=s\b)", "’", html.unescape(n or "")), flags=re.I)).strip(" .,;-")
def show(n):
    n = tidy(n)
    if n.isupper() or n.islower(): n = re.sub(r"[A-Za-z][A-Za-z']*", lambda m: m[0].upper() if len(m[0]) < 4 and m[0].upper() in ("PAC", "LLC", "LP", "LLP", "USA", "US", "NY", "NYC", "UAW", "CWA", "II", "III", "IV", "PC", "PA", "CO") else m[0] if m[0].lower() in ("of", "and", "the", "for") and m.start() else m[0].capitalize(), n.lower())
    return n


SAME = [(r"\bASSOC\b|\bASSN\b", "ASSOCIATION"), (r"\bCOMM\b|\bCMTE\b|\bCMTTE\b", "COMMITTEE"), (r"POLITICAL ACTION COMMITTEE", "PAC"), (r"^SEIU( INTERNATIONAL| COPE)?$|^SERVICE EMPLOYEES INTERNATIONAL UNION( POLITICAL .*| COPE)?$", "SEIU"), (r"^AMERICAN FEDERATION STATE COUNTY .*|^AFSCME$", "AFSCME"), (r"^LYFT.*", "LYFT"), (r"^UBER( TECHNOLOGIES)?$", "UBER"), (r"^(MAPLEBEAR.*|INSTACART.*)", "INSTACART"), (r"^DEMOCRATIC GOVERNORS ASSOCIATION.*|^DGA$", "DEMOCRATIC GOVERNORS ASSOCIATION"), (r"^REPUBLICAN GOVERNORS ASSOCIATION.*|^RGA$", "REPUBLICAN GOVERNORS ASSOCIATION"), (r"^REPUBLICAN STATE LEADERSHIP COMMITTEE.*|^RSLC$", "REPUBLICAN STATE LEADERSHIP COMMITTEE")]
def org(n):
    k = key(n, hand=False)
    for a, b in SAME: k = re.sub(a, b, k)
    return k.strip()


PROPER = {"SEIU": "Service Employees International Union (SEIU)", "AFSCME": "AFSCME", "LYFT": "Lyft", "UBER": "Uber", "INSTACART": "Instacart", "DEMOCRATIC GOVERNORS ASSOCIATION": "Democratic Governors Association", "REPUBLICAN GOVERNORS ASSOCIATION": "Republican Governors Association", "REPUBLICAN STATE LEADERSHIP COMMITTEE": "Republican State Leadership Committee"}
NICK = {"jeff": "jeffrey", "ken": "kenneth", "mike": "michael", "bill": "william", "bob": "robert", "rob": "robert", "tom": "thomas", "tim": "timothy", "dick": "richard", "rich": "richard", "liz": "elizabeth", "jim": "james", "steve": "steven", "stephen": "steven", "dave": "david", "chris": "christopher", "dan": "daniel", "joe": "joseph", "greg": "gregory", "ed": "edward", "ron": "ronald", "don": "donald"}
def pkey(n):   # first and last word of a person's name
    w = [x for x in re.findall(r"[a-z]+", n.lower()) if x not in ("jr", "sr", "ii", "iii", "iv", "mr", "mrs", "ms", "dr", "hon", "md", "esq")]; return (NICK.get(w[0], w[0]) + " " + w[-1]) if len(w) > 1 else ""


def state(ab, raw, dst):
    rk = {}; dk = {}; P = collections.defaultdict(lambda: [0.0] * len(YEARS)); tot = [0.0] * len(YEARS); cnt = [0] * len(YEARS); spell = collections.defaultdict(collections.Counter); served = False
    for r in globals()[ab](raw):
        if r[0] is None: tot[r[1] - Y0] = r[2]; cnt[r[1] - Y0] = r[3]; served = True; continue
        c, k, d, per, a, y, home = r
        if not Y0 <= y <= Y1 or not a or abs(a) > 3e8 or (ab, round(a)) in TYPO: continue
        c = tidy(c)
        if not c or re.search(r"act ?blue|win ?red", c, re.I): continue
        if not served and ab not in ("NY", "WA"): tot[y - Y0] += a; cnt[y - Y0] += 1
        if abs(a) < 200 or SKIP.search(d or "") : continue
        d = tidy(d); kc = pkey(c) if k == "c" and "," not in c and len(c.split()) < 5 and not re.search(r"\b(for|friends|committee|elect|citizens)\b", c, re.I) else org(c); kd = ("~" + pkey(d) + "|" + (home or "").strip().upper()[:2]) if per and pkey(d) else org(d)
        if not kc or not kd or kc == kd: continue      # a committee moving money between its own accounts
        spell[kc][show(re.sub(r"\s*\(.*?\)", "", c) if k == "c" else c)] += 1; spell[kd][show(d)] += 1; rk[kc] = k; dk[kd] = 1 if per else 0; P[kc, kd][y - Y0] += a
    nm = lambda k: PROPER.get(k) or spell[k].most_common(1)[0][0]; rec = lambda v: v[-1] + v[-2]; both = lambda v: sum(v[-4:])
    # a recent window of four years picks who is shown; yearly numbers go back to the first year
    R, G = collections.Counter(), collections.Counter()
    for (c, d), v in P.items(): R[c] += both(v); G[d] += both(v)
    R0 = [c for c, _ in R.most_common(140)]; G0 = [d for d, _ in G.most_common(160)]; sr, sg = set(R0), set(G0); L = [(c, d, v) for (c, d), v in P.items() if sum(v) >= 2000 and (c in sr or d in sg)]; L.sort(key=lambda q: -both(q[2])); L = L[:2600]
    ids = {}; N = []
    def at(k, t):
        if (k, t) not in ids: ids[k, t] = len(N); N.append([nm(k), t if t in "cpba" else "i" if dk.get(k) else "o", *([round(sum(q)) for q in ()])])
        return ids[k, t]
    # the same organisation can give and receive: one entry for both
    alias = {}
    def one(k, giver):
        t = rk[k] if k in rk else ("g" if giver else "a"); return at(k, t)
    out = [[one(d, 1), one(c, 0), [round(x) for x in v]] for c, d, v in L]
    big = lambda C, l, g: [[one(k, g), round(C[k])] for k in l[:60] if C[k] > 0]
    o = {"y0": Y0, "tot": [round(x) for x in tot], "n": cnt, "names": N, "links": out, "to": big(R, R0, 0), "from": big(G, G0, 1), "src": SRC[ab][1:], "note": NOTE.get(ab, "")}
    os.makedirs(dst + "/p", exist_ok=True); json.dump(o, open(f"{dst}/p/{ab}.json", "w"), ensure_ascii=False, separators=(",", ":")); print(ab, "total $M by year", [round(x / 1e6) for x in tot], "gifts", sum(cnt), "links", len(out), os.path.getsize(f"{dst}/p/{ab}.json"), "\n   FROM", [(N[i][0], N[i][1], round(v / 1e6, 1)) for i, v in o["from"][:9]], "\n   TO", [(N[i][0], N[i][1], round(v / 1e6, 1)) for i, v in o["to"][:9]], flush=True)


def join(dst):
    D = {}; tot = {}
    for ab in SRC:
        p = f"{dst}/p/{ab}.json"
        if not os.path.exists(p): continue
        o = json.load(open(p)); tot[ab] = o["tot"]
        for d, c, v in o["links"]:
            n, t = o["names"][d][:2]; k = ("~" + pkey(n)) if t == "i" else org(n)
            e = D.setdefault(k, [n, t, [0] * len(YEARS), {}]); e[2] = [a + b for a, b in zip(e[2], v)]; e[3][ab] = e[3].get(ab, 0) + sum(v[-4:])
    top = sorted(D.values(), key=lambda e: -sum(e[2][-4:]))[:300]
    json.dump({"y0": Y0, "tot": tot, "src": SRC, "top": [[n, t, y, dict(sorted(s.items(), key=lambda q: -q[1])[:8])] for n, t, y, s in top]}, open(dst + "/statepol.json", "w"), ensure_ascii=False, separators=(",", ":")); print(len(tot), "states", os.path.getsize(dst + "/statepol.json")); [print(e[0], e[1], round(sum(e[2][-4:]) / 1e6, 1), {k: round(v / 1e6, 1) for k, v in e[3].items()}) for e in top[:40]]


if __name__ == "__main__":
    raw, dst = sys.argv[1:3]; os.makedirs(raw, exist_ok=True)
    if sys.argv[3:] == ["all"]: join(dst)
    else:
        for ab in sys.argv[3:] or SRC:
            try: state(ab, raw, dst)
            except Exception as e:
                import traceback; traceback.print_exc(); print("::warning::", ab, "was missed:", repr(e)[:120])
