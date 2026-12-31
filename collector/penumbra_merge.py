"""Puts the Justice Department emails together with the House ones already published.

python penumbra_merge.py MSGS.pkl HOUSE_DIR NAMES_DIR OUT DOCS_DIR       HOUSE_DIR is what penumbra.py wrote

Same protections as penumbra.py, and stricter, because this release is far bigger and left more names visible:
  - only the listed public people, and no conversations with his household staff, who booked travel for the women around him
  - every other name is hidden; a message that has one and touches on girls, models, looks, travel papers or the cases is held back whole"""
import collections, datetime as dt, json, os, pickle, re, sys
import warnings
from dateutil import parser as when, tz
import penumbra as A
from penumbra_people import PEOPLE
warnings.filterwarnings("ignore")
CAREFUL = {"Ghislaine Maxwell", "Jean-Luc Brunel", "Faith Kates"}          # here a message is held even with no name in it
STAFF = {"Lesley Groff", "Larry Visoski"}
CUT = 900
MORE = re.compile(r"\bmodels?\b|\bmodell?ing\b|blond|brunette|\bpretty\b|beautiful|gorgeous|\bcute\b|\bsexy\b|\bhot\b|breast|boob|\btits?\b|\bass\b|pussy|naked|lingerie|bikini|\bvirgin\b|russian|ukrain|\bboyfriend|girlfriend|\bpics?\b|photos?\b|\bflight|\bticket|\bvisas?\b|passport|\broommate|\bapartment|tuition|\b(?:1\d|2[0-5])\s?(?:yo|y\.?o\.?|yrs?|years?(?:\s|-)old)\b|\bmasseu|\btherapist|\bbody\b|\bkiss|\bseduc|slut|whore|\bbitch|escort|hooker|\bfuck", re.I)
SMEARS = re.compile(r"\b(?:girls|women|accusers|victims|plaintiffs)\b[\s\S]{0,260}\b(?:liars?|lying|lied|misleading|credib\w*|drug\w*|extort\w*|prostitut\w*|fabricat\w*|for money|got money|shakedown)\b", re.I)
TZ = {"EST": -18000, "EDT": -14400, "CST": -21600, "CDT": -18000, "MST": -25200, "MDT": -21600, "PST": -28800, "PDT": -25200, "GMT": 0, "UTC": 0, "BST": 3600, "CET": 3600, "CEST": 7200}
TAIL = re.compile(r"\n[>\s]*From:[\s\S]*$|\n[>\s]*(?:On|Le|El|Am) [^\n]{5,90}(?:\n[^\n]{0,80})?\bwrote[\s\S]*$|\*{4,}[\s\S]*$|\bconfidential, may be attorney[\s\S]*$|the information contained in this[\s\S]*$|\n\s*-{3,}\s*(?:Original|Forwarded)[\s\S]*$|--[0-9a-f]{16,}[\s\S]*$|\bconversation-id \d+[\s\S]*$|</?(?:integer|key|dict|real|string|plist)\b[\s\S]*$|\n[>\s]*(?:O[n=]|=n|Le|Am) [^\n]{0,60}\b(?:19|20)\d\d\b[\s\S]{0,200}?\bwr\S{0,4}:[\s\S]*$|(?:\n\s*--)?\s*\n\s*(?:please note|sorry for all the typos.*)\s*$|\n[>\s]*(?:O[n=]|=n)\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,? [A-Z][a-z]{2,8} \d{1,2}, 20\d\d[\s\S]*$|\n\s*-- *\n?\s*$", re.I)


HTML = re.compile(r"<[=\s]?/?[a-z=]{1,12}(?:\s[^<>]{0,300})?/?>|^(?:\s*=?[a-z=]{1,11}(?:\s+(?:type|class|dir|style)=[^>]{0,120})?>\s*)+|&(?:nbsp|=nbsp|amp|lt|gt|quot|#\d+);|=(?:C2|A0|20|=3D)\b", re.I)
NOTE = re.compile(r"\s*(?:=?[A-Z]\d)?\s*please n=?o?=?t?=?e?\s+(?:The\s+)?in=?f[\s\S]*$|\s*(?:=?[A-Z]\d)?\s*please\s+n=?o?=?t=?e?\s*$|\bnote: ?this message including any attachments[\s\S]*$|copyright -\s?all right[\s\S]*$|Confidential Treatment Requested by[\s\S]*$", re.I)
NEAR = re.compile(r"(?im)^[>\s]*from\s*:[^\n]*(?:\n[^\n]{1,80}){0,1}|\n?[^\n]{0,140}\n?[^\n]{0,160}\bwrote\s*:")
HIM = re.compile(r"j=?e=?e*[=vy]?.?a?=?ca=?tion|je=?f=?f=?r=?ey|j=ffrey|jef=rey|epstein|jeff\b|\bjee\b", re.I)


def second_look(C, docs):
    """Reads the line right above each message in the document again, without the parser. Returns the messages it says someone else wrote."""
    import glob, pyarrow.parquet as pq
    by = collections.defaultdict(list); bad = set()
    for n, l in C.items():
        last = A.fold(n).split()[-1].lower().strip(".")
        for m in l:
            if m["doc"].startswith("EFTA") and not m["held"] and len(m["w"]) > 2: by[m["doc"]].append((last, m))
    for f in sorted(glob.glob(docs + "/documents-0*.parquet")):
        for b in pq.ParquetFile(f).iter_batches(10000, columns=["file_key", "full_text"]):
            for k, t in zip(*[c.to_pylist() for c in b.columns]):
                if k not in by or not t: continue
                t = A.fold(t)
                for last, m in by[k]:
                    w = re.findall(r"\w+", A.fold(m["raw"]))[:5]; x = re.search(r"\W+".join(map(re.escape, w)), t) if len(w) > 2 else None
                    h = list(NEAR.finditer(t[max(0, x.start() - 900):x.start()])) if x else None
                    if not h: continue
                    g = h[-1][0]; him = bool(HIM.search(re.split(r"(?i)\bto\s*:", g)[0])); them = last in g.lower()
                    if him != them and him != bool(m["him"]): bad.add(id(m))
    return bad


def people():
    P = {}; rx = []
    for r in PEOPLE.strip().split("\n"):
        n, role, alt = (r.split("|", 2) + [""])[:3]
        if n in P: continue
        P[n] = role; alts = {A.fold(x).lower().strip() for x in [n] + alt.split(";") if x.strip()}
        for a in alts:
            w = re.findall(r"[a-z0-9@._\-]+", a)
            if len(w) > 1 and "@" not in a:
                f, l = map(re.escape, (w[0].strip("."), w[-1].strip(".")))
                if "," in a: rx.append((re.compile(r"\b" + r"\W{0,3}".join(map(re.escape, (x.strip(".") for x in w))) + r"\b"), n))
                else: rx.append((re.compile(rf"\b{f}\b\W{{0,3}}(?:[a-z]{{1,12}}\W{{1,3}}){{0,1}}\b{l}\b|\b{l},\s*{f}\b" if len(w) == 2 else r"\b" + r"\W{0,3}".join(map(re.escape, (x.strip(".") for x in w))) + r"\b"), n))
            else: rx.append((re.compile(rf"^\W*{re.escape(a)}\W*(?:$|[<\[(@])"), n))
    return P, rx


def find(o, rx, memo={}):
    if o not in memo:
        x = A.fold(o).lower().replace("=", ""); memo[o] = tuple(dict.fromkeys(n for r, n in rx if (m := r.search(x)) and x[m.end():m.end() + 2] not in ("'s", "’s")))
    return memo[o]


def stamp(s, kind):
    """In UTC. A plain Sent line in this release is already UTC; a quoted line is the writer's own clock, taken as New York."""
    s = re.sub(r"[=<>\[\]]|\(.*?\)", " ", s)
    if not re.search(r"\b(?:200[1-9]|201\d)\b|\b\d{1,2}[/.]\d{1,2}[/.](?:0\d|1\d)\b", s): return None, 0        # the scan lost part of the year
    try: d = when.parse(re.sub(r"(?<=\d)(st|nd|rd|th)\b| at ", " ", s), fuzzy=True, tzinfos=TZ, default=dt.datetime(1, 1, 1))
    except Exception: return None, 0
    if not dt.datetime(2001, 1, 1) <= d.replace(tzinfo=None) <= dt.datetime(2019, 8, 10): return None, 0
    if d.tzinfo: return d.astimezone(tz.UTC).replace(tzinfo=None), 3
    return (d, 2) if kind == "h" else (d.replace(tzinfo=tz.gettz("America/New_York")).astimezone(tz.UTC).replace(tzinfo=None), 1)


def words(t): return re.findall(r"[a-z0-9']+", re.sub(r"\[\w+\]", " ", t.lower()))


def same(a, b):
    """The same email read twice, off two scans."""
    x, y = a["w"], b["w"]
    if a["him"] != b["him"]: return False
    apart = abs((a["d"] - b["d"]).total_seconds()) if a["d"] and b["d"] else None
    if apart is not None and apart > 100000: return False
    if len(x) < 5 or len(y) < 5:
        return "".join(x)[:30] == "".join(y)[:30] and (apart is None or apart < 130 or min(apart % 3600, 3600 - apart % 3600) < 70)
    s, t = set(x[:60]), set(y[:60]); return len(s & t) >= .72 * min(len(s), len(t)) and (apart is not None or len(x) > 9)


def main(src, house, names, dst, docs=None):
    P, rx = people(); st = collections.Counter(); C = collections.defaultdict(list); M = pickle.load(open(src, "rb")); T = []
    for a, o, d, sub, b, doc, kind, n in M:
        st["read"] += 1; who = [w for w in find(o, rx) if w not in STAFF]
        if not who: continue
        if not a: who = who[:1]
        b = NOTE.sub("", HTML.sub(" ", TAIL.sub("", "\n" + b))).strip(); b = re.sub(r"(?:\s+\d{1,2})+\s*$", "", b) if len(b) > 8 else b; b = re.sub(r"\[REDACTED\]", "[redacted]", b); b = re.sub(r"[ \t]+", " ", b).strip(" >\n*-=")
        if not re.search(r"[A-Za-z]{2}", b): continue
        T.append((a, who, d, sub, b, doc, kind, n))
    st["with someone listed"] = len(T); F, L = A.load_names(names); mask = A.Mask([t[4] + " " + t[3] for t in T], F, L); memo = {}
    for a, who, d, sub, b, doc, kind, n in T:
        when_, sure = stamp(d, kind); own = {x for w in who for x in re.findall(A.W, w)} | {"jeffrey", "epstein"}
        k = (tuple(sorted(own)), sub, b)
        if k not in memo:
            t, h = mask(b.replace("[redacted]", " [redacted] "), own); s2, hs = mask(re.sub(r"^((re|fw|fwd)\s*:\s*)+", "", sub.replace("[REDACTED]", ""), flags=re.I).strip(), own); hid = h or hs or "[redacted]" in t.lower() or A.INITIALS.search(b); both = b + " " + sub
            held = bool(hid and (A.RISK.search(both) or MORE.search(both)) or A.RISK.search(b) and (A.SMEAR.search(b) or SMEARS.search(b)) or CAREFUL & set(who) and (A.RISK.search(both) or MORE.search(both))); memo[k] = (re.sub(r"\s*\[redacted\]\s*", " [redacted] ", t).strip(), s2, held)
        t, s2, held = memo[k]; full = len(t)
        for w in who: C[w].append(dict(d=when_, sure=sure, him=a, sub=s2[:140], t=t, held=held, doc=doc, full=full, raw=b[:120], w=words(t), bad=t.count("=") * 3, red=t.count("[redacted]"), house=0))
    H = {p[0]: p for p in json.load(open(house + "/people.json"))["people"]}; out = {}
    for n, p in H.items():
        for q in json.load(open(f"{house}/c/{p[1]}.json")):
            d = when.parse(q[0]) if q[0] else None
            C[n].append(dict(d=d, sure=1, him=q[1], sub=q[3], t=q[4], held=bool(q[6] & 1), doc="HOUSE_OVERSIGHT_" + q[5], full=q[7] or len(q[4]), w=words(q[4]), bad=0, red=0, raw="", house=1, who=q[2])); st["house"] += 1
    os.makedirs(dst + "/c", exist_ok=True); R = []; wrong = second_look(C, docs) if docs else set(); st["dropped by the second look"] = len(wrong)
    for n, l in C.items():
        l = [m for m in l if id(m) not in wrong]
        l.sort(key=lambda m: (m["d"] is None, m["d"] or dt.datetime.max)); keep = []; idx = collections.defaultdict(list)
        for m in l:                                                     # one copy of each, the cleanest scan with the surest time
            if m["house"] and m["held"]: keep.append(dict(m, n=1)); continue
            near = {i for w in (m["w"][:12] or ["-"]) for i in idx[w][-60:]}; o = next((keep[i] for i in sorted(near, reverse=True) if same(m, keep[i])), None)
            if o is None:
                for w in m["w"][:12] or ["-"]: idx[w].append(len(keep))
                keep.append(dict(m, n=1)); continue
            o["n"] = o.get("n", 1) + 1; o["held"] = o["held"] or m["held"]
            if (m["sure"], -m["bad"]) > (o["sure"], -o["bad"]) and m["d"]: o["d"], o["sure"] = m["d"], m["sure"]
            if m["red"] > o["red"] or m["red"] == o["red"] and (-m["bad"], -abs(len(m["t"]) - len(o["t"]))) > (-o["bad"], 0) and len(m["w"]) >= .8 * len(o["w"]): o.update({k: m[k] for k in ("t", "doc", "full", "bad", "red", "w", "raw")}); o["sub"] = o["sub"] or m["sub"]
            o["sub"] = o["sub"] or m["sub"]
        two = collections.defaultdict(lambda: [[], []])                 # the same words under both speakers: one scan was split wrongly
        for m in keep:
            if len(m["w"]) > 3: two["".join(m["w"])[:70]][int(m["him"])].append(m)
        bad = set()
        for x, y in two.values():
            if x and y:
                f = lambda l: (sum(m["sure"] >= 2 for m in l), sum(m["n"] for m in l)); st["said by both, settled or dropped"] += 1
                e = lambda l: min((m["d"] for m in l if m["d"] and m["sure"] >= 2), default=None); a, b = e(x), e(y)
                bad |= {id(m) for m in (y if a and b and a < b and f(x)[0] else x if a and b and b < a and f(y)[0] else x if f(x) < f(y) else y if f(y) < f(x) else x + y)}      # quoted back later: the first one wrote it
        keep = [m for m in keep if id(m) not in bad]; keep.sort(key=lambda m: (m["d"] is None, m["d"] or dt.datetime.max)); shown = sum(not m["held"] for m in keep)
        if shown < 2: st["people dropped, fewer than 2 messages"] += 1; continue
        J = []
        for m in keep:
            t = "" if m["held"] else m["t"]; long = len(t) > CUT + 200
            J.append([m["d"].strftime("%Y-%m-%dT%H:%M") if m["d"] else "", int(m["him"]), m.get("who", ""), "" if m["held"] else m["sub"], t[:CUT].rsplit(" ", 1)[0] if long else t, m["doc"], int(m["held"]), m["full"] if long or m["house"] and m["full"] > len(t) and t else 0])
        slug = re.sub(r"[^a-z]+", "-", A.fold(n).lower()).strip("-"); y = collections.Counter(m[0][:4] for m in J if m[0]); json.dump(J, open(f"{dst}/c/{slug}.json", "w"), ensure_ascii=False, separators=(",", ":"))
        dated = [m[0] for m in J if m[0]] or [""]
        R.append([n, slug, P.get(n) or H[n][2], len(J), sum(m[1] for m in J), sum(m[6] & 1 for m in J), dated[0][:10], dated[-1][:10], [y.get(str(q), 0) for q in range(2001, 2020)]]); st["published"] += len(J); st["held"] += sum(m[6] & 1 for m in J)
    R.sort(key=lambda p: -p[3]); json.dump({"people": R, "from": 2001, "stats": st}, open(dst + "/people.json", "w"), ensure_ascii=False, separators=(",", ":")); return R, st


if __name__ == "__main__":
    R, st = main(*sys.argv[1:6]); print(dict(st)); [print(p[:8]) for p in R]
