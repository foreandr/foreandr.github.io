"""How each group is represented, and how much money it holds in each industry. No person is tagged: every number here is a published total.

python moneyflows_groups.py RAW OUT.json

Congress and parliaments are typed in from the reports named in SEATS (read 30 Dec 2026), because they come as reports and not as data. The rest is downloaded:
  Census Annual Business Survey    sales of private companies by the race of the owner, for each industry
  EEOC EEO-1 public file           top executives by race, for each industry
  Federal Reserve accounts         shares, private business and all wealth by race, every quarter
There is no official file of owners or executives by religion, so there is no such table. Guessing it from names is not done here.
"""
import csv, io, json, os, re, sys, urllib.request, zipfile

UA = {"User-Agent": "Mozilla/5.0"}
PEW = "https://www.pewresearch.org/religion/2025/01/02/faith-on-the-hill-2025/"
CRS = "https://www.everycrsreport.com/reports/R48535.html"
QF = "https://www.census.gov/quickfacts/fact/table/US/RHI825225"
# rows: [group, seats in all, share of the public in %, {extra counts}]. Congress members can be in two race groups.
SEATS = [
 {"id": "us-race", "name": "US Congress", "by": "Race", "year": "2025-26", "of": 535, "cols": ["House", "Senate"], "den": [435, 100],
  "rows": [["White, not Hispanic", 56.1, 310, 84], ["Black", 13.5, 59, 5], ["Hispanic", 20.5, 47, 6], ["Asian", 6.9, 18, 3], ["Native American", 2.1, 3, 1]],
  "src": [["Congressional Research Service", CRS], ["Pew Research Center", "https://www.pewresearch.org/short-reads/2025/01/21/119th-congress-brings-new-growth-in-racial-ethnic-diversity-to-capitol-hill/"], ["Census Bureau", QF]],
  "note": "Voting members as of August 2025. Members choose their own group and can be in two, so the rows don’t add up to 535. The white row is everyone Pew did not count in another group in January 2025."},
 {"id": "us-race-next", "name": "Next US Congress, from 3 January", "by": "Race", "year": "2027-28", "of": 541, "cols": ["House", "Senate"], "den": [441, 100],
  "rows": [["Black", 13.5, 61, 7], ["Hispanic", 20.5, 57, 6], ["Asian or Pacific Islander", 7.2, 23, 3], ["Native American", 2.1, 5, 2]],
  "src": [["DemList count, December 2026", "https://www.demlist.com/demdaily-the-composition-of-the-new-congress/"], ["Census Bureau", QF]],
  "note": "An early count by a Democratic newsletter, made while two Louisiana seats were still open. It includes the six members who can’t vote, so don’t compare it exactly with the current Congress. To be replaced when the official count is out."},
 {"id": "us-faith", "name": "US Congress", "by": "Religion", "year": "2025-26", "of": 532, "cols": ["House", "Senate", "Democrats", "Republicans"], "den": [433, 99, 262, 270],
  "rows": [["Protestant", 40, 237, 58, 111, 184], ["Catholic", 20, 126, 24, 83, 67], ["Jewish", 2, 23, 9, 29, 3], ["Latter-day Saint", 1, 6, 3, 0, 9], ["Orthodox Christian", 1, 6, 0, 2, 4], ["Muslim", 1, 4, 0, 4, 0], ["Hindu", 1, 4, 0, 4, 0], ["Buddhist", 1, 2, 1, 3, 0], ["No religion", 28, 3, 0, 2, 1], ["Would not say", 2, 17, 4, 20, 1]],
  "prev": {"year": "2023-24", "of": 534, "n": {"Protestant": 303, "Catholic": 148, "Jewish": 33, "Latter-day Saint": 9, "Orthodox Christian": 8, "Muslim": 3, "Hindu": 2, "Buddhist": 2, "No religion": 1, "Would not say": 20}},
  "src": [["Pew Research Center, from CQ Roll Call’s survey of members", PEW]],
  "note": "Members say their own religion. Shares of the public are of adults, and 1% is rounded. Democrats include independents who sit with them."},
 {"id": "us-prot", "name": "Protestants in the US Congress", "by": "Religion", "year": "2025-26", "of": 532, "cols": ["House", "Senate", "Democrats", "Republicans"], "den": [433, 99, 262, 270],
  "rows": [["Baptist", 11, 63, 12, 29, 46], ["Methodist", 3, 22, 4, 16, 10], ["Presbyterian", 2, 15, 11, 11, 15], ["Episcopalian", 1, 16, 6, 13, 9], ["Lutheran", 3, 13, 6, 8, 11], ["Nondenominational", 8, 10, 3, 3, 10], ["Pentecostal", 4, 1, 1, 0, 2]],
  "prev": {"year": "2023-24", "of": 534, "n": {"Baptist": 67, "Methodist": 31, "Presbyterian": 25, "Episcopalian": 22, "Lutheran": 22, "Nondenominational": 15, "Pentecostal": 2}},
  "src": [["Pew Research Center, from CQ Roll Call’s survey of members", PEW]],
  "note": "Another 101 members only said Christian or Protestant. No source counts white Anglo-Saxon Protestants as a group. Episcopalians and Presbyterians are the churches most tied to that label, but not all of their members are white."},
 {"id": "uk-race", "name": "UK House of Commons", "by": "Race", "year": "since July 2024", "of": 650, "cols": ["MPs"], "den": [650],
  "rows": [["Ethnic minority", 16, 90]], "prev": {"year": "2019", "of": 650, "n": {"Ethnic minority": 66}},
  "src": [["House of Commons Library", "https://commonslibrary.parliament.uk/research-briefings/sn01156/"]], "note": "The Library’s estimate. There is no official list."},
 {"id": "uk-faith", "name": "UK House of Commons", "by": "Religion", "year": "since July 2024", "of": 650, "cols": ["MPs"], "den": [650],
  "rows": [["Muslim", 6.5, 25], ["Jewish", 0.5, 14], ["Sikh", 0.9, 12], ["Hindu", 1.7, 9]],
  "src": [["Religion Media Centre", "https://religionmediacentre.org.uk/?p=28389"], ["2021 census", "https://www.ons.gov.uk/peoplepopulationandcommunity/culturalidentity/religion/bulletins/religionenglandandwales/census2021"]],
  "note": "A press count, not an official one. Shares of the public are for England and Wales. About 40% of MPs swore in without a holy book, but some of them are religious, so there is no number here for no religion."},
 {"id": "ca-race", "name": "Canadian House of Commons", "by": "Race", "year": "since April 2025", "of": 343, "cols": ["MPs"], "den": [343],
  "rows": [["Visible minority", 26.5, 62], ["Indigenous", 5.0, 12]], "prev": {"year": "2021", "of": 338, "n": {"Visible minority": 53}},
  "src": [["Canadian Parliamentary Review", "https://www.revparlcan.ca/?p=11887"], ["CBC, Indigenous MPs", "https://www.cbc.ca/1.7521841"]],
  "note": "Visible minority is the census term. Among citizens, who are the ones who can vote, the share is 19.5%. The one count of Canadian MPs by religion guessed from names, so it is left out."},
]

# industries people ask about: [name, Census codes tried in order, EEOC code]
IND = [["Weapons and aircraft", ["3364"], None], ["Vehicles, ships and aircraft", ["336"], "336"], ["Broadcasting", ["516", "5161"], "515"], ["Newspapers, books and software", ["513"], "511"], ["Film, TV and music", ["512"], "512"],
       ["Banks and lenders", ["522"], "522"], ["Investing and trading", ["523"], "523"], ["Insurance", ["524"], "524"], ["Real estate", ["531"], "531"], ["Drugs and chemicals", ["325"], "325"], ["Oil and gas", ["211"], "211"],
       ["Computers and chips", ["334"], "334"], ["Hospitals", ["622"], "622"], ["Construction", ["23"], "23"], ["Hotels", ["721"], "721"], ["Restaurants and bars", ["722"], "722"], ["Trucking", ["484"], "484"], ["Farming", [], "11"], ["All industries", ["00"], "00"]]
GR = ["White", "Black", "Hispanic", "Asian", "Native American", "Pacific Islander"]


def get(url, path=None):
    if path and os.path.exists(path) and os.path.getsize(path) > 1000: return path
    d = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
    if not path: return d
    open(path + ".part", "wb").write(d); os.replace(path + ".part", path); return path


def owners(raw):
    """Newest year of the business survey. Sales split into: no single owner's race (mostly listed companies), then each group."""
    base = "https://www2.census.gov/programs-surveys/abs/data/"
    for y in sorted(set(re.findall(r'href="(20\d\d)/"', get(base).decode("latin1"))), reverse=True):
        m = re.findall(r'href="(AB\d\d00CSA01\.zip)"', get(base + y + "/").decode("latin1"))
        if m: break
    z = zipfile.ZipFile(get(base + y + "/" + m[0], f"{raw}/{m[0]}")); f = z.open([n for n in z.namelist() if n.endswith(".dat")][0])
    H = {h: i for i, h in enumerate(f.readline().decode("latin1").strip("#\r\n").split("|"))}; T = {}; lab = {}; year = 0
    for l in f:
        if not l.startswith(b"0100000US|"): continue
        r = l.decode("latin1").rstrip("\r\n").split("|"); q = lambda k: r[H[k]]
        if q("SEX") not in ("001", "096", "098") or q("VET_GROUP") not in ("001", "096", "098"): continue
        year = int(q("YEAR")); T[q("NAICS2022"), q("RACE_GROUP"), q("ETH_GROUP")] = (int(q("RCPPDEMP") or 0), q("RCPPDEMP_F"), int(q("FIRMPDEMP") or 0)); lab[q("NAICS2022")] = q("NAICS2022_LABEL")
    out = []
    for name, codes, _ in IND:
        c = next((c for c in codes if (c, "00", "001") in T), None)
        if not c: print("owners: no row for", name); continue
        v = lambda rg, eg="001": (lambda t: None if not t or t[1] else t[0] * 1000)(T.get((c, rg, eg)))
        out.append([name, c, lab[c], v("00"), v("98", "098"), [v("30", "029"), v("40"), v("00", "020"), v("60"), v("50"), v("70")], v("30")])
    return {"year": year, "rows": out}


def bosses(raw):
    import openpyxl
    page = get("https://www.eeoc.gov/data/eeo-1-employer-information-report-statistics").decode("utf8", "ignore"); S = {}
    for u in sorted(set(re.findall(r'href="([^"]*EEO1[^"]*PUF\.xlsx)', page))):
        y = re.search(r"EEO1(?:%20|_)(20\d\d)", u)[1]; p = get("https://www.eeoc.gov" + u, f"{raw}/eeo{y}.xlsx"); w = openpyxl.load_workbook(p, read_only=True).worksheets[0]; w.reset_dimensions(); it = w.iter_rows(values_only=True); H = {str(h).strip().upper(): i for i, h in enumerate(next(it))}; seen = 0
        for r in it:
            if any(r[H[k]] for k in ("REGION", "DIVISION", "STATE", "CBSA", "COUNTY") if k in H) or not r[0]:
                if seen: break
                continue
            seen += 1; code = str(r[H["NAICS3"]] or r[H["NAICS2"]] or "00"); n = lambda k: None if str(r[H[k]]).strip() in ("*", "None", "") else int(r[H[k]]); S.setdefault(code, {})[int(y)] = [n("TOTAL1")] + [n(k + "1") for k in ("WHT", "BLKT", "HISPT", "ASIANT", "AIANT", "NHOPIT")]
        print("bosses", y, seen, "rows")
    for a, b in (("516", "515"), ("513", "511")):          # the industry codes changed in 2022
        for y, v in S.get(a, {}).items(): S.setdefault(b, {}).setdefault(y, v)
    return {"rows": [[name, c, sorted([y] + v for y, v in S[c].items() if v[0])] for name, _, c in IND if c and c in S]}


def wealth(raw):
    z = zipfile.ZipFile(io.BytesIO(get("https://www.federalreserve.gov/releases/z1/dataviz/download/zips/dfa.zip"))); out = {}
    for r in csv.DictReader(io.StringIO(z.read("dfa-race-levels-detail.csv").decode())):
        d = out.setdefault(r["Date"], {}); d[r["Category"]] = [int(r[k]) for k in ("Net worth", "Corporate equities and mutual fund shares", "Miscellaneous other equity", "Household count")]
    last = max(out); keep = [d for d in sorted(out) if d.endswith(last[-2:])]
    return {"now": last, "groups": ["White", "Black", "Hispanic", "Other"], "what": ["All wealth", "Shares and funds", "Private business"], "rows": [[int(d[:4])] + [out[d][g] for g in ("White", "Black", "Hispanic", "Other")] for d in keep]}


if __name__ == "__main__":
    raw, dst = sys.argv[1:3]; os.makedirs(raw, exist_ok=True); o = {"seats": SEATS, "groups": GR, "wealth": wealth(raw), "owners": owners(raw), "bosses": bosses(raw)}
    assert len(o["owners"]["rows"]) > 12 and len(o["bosses"]["rows"]) > 12 and o["wealth"]["rows"]
    json.dump(o, open(dst, "w"), ensure_ascii=False, separators=(",", ":")); print("wrote", dst, os.path.getsize(dst))
