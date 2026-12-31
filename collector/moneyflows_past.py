"""History for Money Flows: the same official sources, year by year, boiled down to totals so it only has to be fetched once.
Run: python collector/moneyflows_past.py RAW PAST [part ...]   parts: spend fec irs uk
A finished file is never fetched again. Delete it to redo it.
"""
import concurrent.futures as cf, csv, gzip, io, json, re, subprocess, sys, time, zipfile
from collections import Counter as C
from pathlib import Path
ARGS = sys.argv[:]; sys.argv = [ARGS[0], ARGS[1]]
import moneyflows_get as G
from moneyflows_names import who
RAW, PAST = Path(ARGS[1]), Path(ARGS[2]); PAST.mkdir(parents=True, exist_ok=True); FIRST = 2016
def done(n): return (PAST / n).exists()
def put(n, o):
    with gzip.open(PAST / (n + ".part"), "wt", compresslevel=9) as f: json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    (PAST / (n + ".part")).rename(PAST / n); print(n, len(o), flush=True)

def spend():
    now = json.loads((RAW / "us_spend.json").read_text()); jobs = sorted({(r[0], r[1], r[2], r[3]) for r in now["rows"] if not (r[0] == "toptier" and r[2] == "Department of Defense" and r[3] == "contract")})
    CODE = {"contract": ["A", "B", "C", "D"], "grant": ["02", "03", "04", "05"]}
    for fy in range(FIRST, G.FY + 1):
        n = f"spend_{fy}.json.gz"
        if done(n): continue
        def run(j):
            tier, name, top, kind = j; out = []
            for pg in range(1, 4):
                f = {"type": "awarding", "tier": tier, "name": name, **({"toptier_name": top} if tier == "subtier" else {})}
                r = G.J(G.U + "search/spending_by_category/recipient/", {"filters": {"agencies": [f], "time_period": [{"start_date": f"{fy - 1}-10-01", "end_date": f"{fy}-09-30"}], "award_type_codes": CODE[kind]}, "limit": 100, "page": pg}); l = [[tier, name, top, kind, x["recipient_id"], x["name"], round(x["amount"])] for x in r["results"] if x["amount"] >= 5e6]; out += l
                if len(l) < 100 or not r["page_metadata"]["hasNext"]: break
            return out
        with cf.ThreadPoolExecutor(6) as ex: put(n, [x for l in ex.map(run, jobs) for x in l])

IN, BACK = {b"10", b"11", b"15", b"15C", b"15E", b"30", b"31", b"32", b"30E", b"31E", b"32E"}, {b"20Y", b"21Y", b"22Y"}; CONDUIT = {b"C00401224", b"C00694323"}
def fec():
    """Per calendar year: committee to candidate, outside spending, and everyone who gave $100,000 or more in a cycle."""
    for cy in range(FIRST, G.CYCLE + 1, 2):
        n = f"fec_{cy}.json.gz"; live = cy == G.CYCLE
        if done(n) and not live: continue
        s = f"{cy % 100:02d}"; url = f"https://www.fec.gov/files/bulk-downloads/{cy}/"; T = RAW / "fecpast"; T.mkdir(exist_ok=True)
        def get(u, name):
            p = (RAW if live else T) / name
            if not (live and p.exists()): subprocess.run(["curl", "-sSfL", "--retry", "6", "--retry-all-errors", "-A", G.UA, "-o", str(p), url + u], check=True)
            return p
        rows = lambda p, m: csv.reader(io.TextIOWrapper(zipfile.ZipFile(p).open(m), "latin1"), delimiter="|", quoting=csv.QUOTE_NONE)
        cm = {r[0]: [r[1], r[8], r[9], r[10], r[12], r[13], r[14], r[6]] for r in rows(get(f"cm{s}.zip", "cm.zip"), "cm.txt")}; cn = {r[0]: [r[1], r[2], r[4]] for r in rows(get(f"cn{s}.zip", "cn.zip"), "cn.txt")}; P, I = C(), C()
        for r in rows(get(f"pas2{s}.zip", "pas2.zip"), "itpas2.txt"):
            if r[5] in ("24K", "24Z", "24E", "24F", "24A", "24N") and r[18] != "X" and r[16]: P[(r[0], r[16], "politics" if r[5] in ("24K", "24Z") else "against" if r[5] in ("24A", "24N") else "for", r[13][-4:])] += float(r[14] or 0)
        no = list(csv.DictReader(open(get(f"independent_expenditure_{cy}.csv", "ie.csv"), encoding="latin1"))); re_ = {r["prev_file_num"] for r in no if r["prev_file_num"] and r["prev_file_num"] != r["file_num"]}
        for r in no:
            if r["file_num"] in re_ or r["spe_id"] not in cm or not r["cand_id"] or r["sup_opp"] not in ("S", "O") or r["fec_election_yr"] not in ("", str(cy)): continue
            m = re.search(r"-(\d\d)$", r["exp_date"] or r["dissem_dt"] or "")
            try: I[(r["spe_id"], r["cand_id"], "for" if r["sup_opp"] == "S" else "against", "20" + m[1] if m else str(cy))] += float(r["exp_amo"] or 0)
            except ValueError: pass
        tp, ti = C(), C()
        for (a, b, t, y), v in P.items(): tp[(a, b, t)] += v
        for (a, b, t, y), v in I.items(): ti[(a, b, t)] += v
        pay = [[*k, round(v)] for k, v in P.items() if k[2] == "politics" or tp[k[:3]] >= ti[k[:3]]] + [[*k, round(v)] for k, v in I.items() if ti[k[:3]] > tp[k[:3]]]; pay = [q for q in pay if q[4] >= 1000 and q[3].isdigit() and FIRST - 1 <= int(q[3]) <= cy]
        z = get(f"indiv{s}.zip", "indiv.zip"); big = {}; p = subprocess.Popen(["unzip", "-p", str(z), "itcont.txt"], stdout=subprocess.PIPE, bufsize=1 << 20)
        for b in p.stdout:
            r = b.split(b"|"); t = r[5]
            if len(r) < 19 or r[18] == b"X" or r[0] in CONDUIT or not (t in IN or t in BACK): continue
            try: v = float(r[14])
            except ValueError: continue
            if abs(v) < 1000: continue
            person = r[6] in (b"IND", b"CAN", b""); k = (r[7], r[9] if person else b"", person); q = big.get(k)
            if q is None: q = big[k] = {}
            c = (r[0], r[13][-4:]); q[c] = q.get(c, 0) + (-abs(v) if t in BACK else v)
        D, O = {}, {}
        for (nm, st, per), q in big.items():
            nm = nm.decode("latin1"); d = D if per else O; k = who(nm) + "|" + st.decode("latin1") if per else nm; e = d.setdefault(k, [nm, C()]); e[1].update({c.decode() + "|" + y.decode("latin1"): v for (c, y), v in q.items()})
        slim = lambda d, lo: {k: [n_, {c: round(v) for c, v in q.items() if abs(v) >= 5000}] for k, (n_, q) in d.items() if sum(q.values()) >= lo}
        D, O = slim(D, 1e5), slim(O, 2.5e5); used = {c.split("|")[0] for d in (D, O) for _, q in d.values() for c in q} | {q[0] for q in pay}
        put(n, {"pay": pay, "people": D, "groups": O, "cm": {k: v for k, v in cm.items() if k in used}, "cn": {k: v for k, v in cn.items() if any(True for _ in (0,)) and k in {q[1] for q in pay} | {v[6] for v in cm.values()}} if len(cn) < 9000 else {k: v for k, v in cn.items() if k in {q[1] for q in pay}}})
        if not live: z.unlink()

def irs():
    """Every large nonprofit's money and big grants, for returns filed before the ones the main collector reads."""
    page = G.ask("https://www.irs.gov/charities-non-profits/form-990-series-downloads").decode(); by = {}
    for u in sorted(set(re.findall(r"https://apps\.irs\.gov/pub/epostcard/990/xml/\d{4}/[^\"]+?\.zip", page))):
        y = int(re.search(r"xml/(\d{4})/", u)[1])
        if y < G.NOW.tm_year - 1: by.setdefault(y, []).append(u)
    (RAW / "irs").mkdir(exist_ok=True); D = RAW / "irspast"; D.mkdir(exist_ok=True)
    for y, us in sorted(by.items(), reverse=True):
        n = f"irs_{y}.json.gz"
        if done(n): continue
        with cf.ProcessPoolExecutor(4) as ex:
            for r in ex.map(G.irszip, us): print(r, flush=True)
        orgs, gr = {}, C(); nm = {}
        for u in us:
            f = RAW / "irs" / (u.rsplit("/", 1)[-1][:-4] + ".jsonl")
            for l in open(f):
                o = json.loads(l); k = (o["ein"], o["end"][:4])
                if o["gave"] > 5e7 and o["gave"] > 2 * (o["rev"] + o["ast"]): continue
                if o["rev"] >= 1e8 or o["ast"] >= 5e8 or o["gave"] >= 1e7:
                    if k in orgs: continue
                    orgs[k] = [o["n"], o["st"], o["rev"], o["ast"], o["gave"], o.get("gov", 0)]
                    for g in o["g"]:
                        if g[2] >= 50000: q = (*k, g[0] if re.fullmatch(r"\d{9}", g[0]) else "", g[1], g[3]); gr[q] += g[2]
            f.unlink()
        put(n, {"orgs": [[*k, *v] for k, v in orgs.items()], "gifts": [[*k, v] for k, v in gr.items()]})
def uk():
    y = G.NOW.tm_year; p = PAST / "uk_gifts.csv.gz"
    if not p.exists():
        b = G.ask(f"https://search.electoralcommission.org.uk/api/csv/Donations?start=0&rows=2&query=&sort=AcceptedDate&order=desc&et=pp&et=ppm&et=tp&et=perpar&et=rd&date=Accepted&from={FIRST}-01-01&to={y - 2}-12-31&prePoll=false&postPoll=true&register=gb&register=ni&register=none", t=400); p.write_bytes(gzip.compress(b)); print("uk", len(b))
if __name__ == "__main__":
    for p in ARGS[3:] or ["spend", "fec", "irs", "uk"]:
        t = time.time()
        try: globals()[p](); print("ok", p, round(time.time() - t), "s", flush=True)
        except Exception as e: print("MISSED", p, repr(e)[:300], flush=True)
