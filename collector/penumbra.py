"""Penumbra: Epstein's emails as conversations, from the estate documents the US House Oversight Committee released on 12 November 2025.

python penumbra.py THREADS.parquet RAW_TEXT.csv NAMES_DIR OUT

THREADS is a public split of the documents into messages, made with an AI that sometimes invented the sender. So nothing in its sender or
recipient columns is trusted: a message is kept only if the scan's own text has it under a From or wrote line with that person's name, and
shows that it went to or came from Epstein.

The release left some victims' names visible, so this works from a short list of public people (penumbra_people.py) and hides everyone else:
  1. Only conversations with someone on the list are written.
  2. Any other name in a message becomes [name]. Anything that looks like a name counts, so some harmless ones go too.
  3. A message that attacks an accuser is held back whole, and so is one that has a hidden name and also talks about victims, abuse, girls or the court cases.
  4. Addresses, phone numbers, account numbers and web links are removed. Long pasted articles are cut.
Text and sender were read off scans by software, so the page tells people to check the document number."""
import collections, csv, hashlib, io, json, os, re, sys, unicodedata, zipfile
import pyarrow.parquet as pq
from dateutil import parser as when
from penumbra_people import EPSTEIN, MENTIONED, MORE_PEOPLE, PEOPLE, PLACES
CUT = 1100
RISK = re.compile(r"victim|survivor|\bjane\s*doe|\bdoe\b|plaintiff|accuser|accus(?:ed|ation)|alleg|under-?\s?age|\bminors?\b|teen|school\s?girl|\bgirls?\b|massage|masseuse|\brape|molest|abus|assault|traffick|prostitut|\bsex|nude|naked|virgin\b|depos(?:ition|ed)|testif|affidavit|settle(?:d|ment)|complaint|lawsuit|subpoena|grand jury|immunity|non-?prosecution|\bNPA\b|\b1[2-7]\s?(?:yr|year|yo\b)|age of consent|\bvisa\b|passport|pregnan|abortion|suicid|overdose|rehab|\bHIV\b|\bSTD\b", re.I)
SMEAR = re.compile(r"\b(she|her|girl|girls|woman|accuser|kan girl)\b[\s\S]{0,260}\b(liar|lying|lied|credib\w*|warrant|never 1\d|drug|extort\w*|prostitut\w*|fabricat\w*)\b|\b(liar|credib\w*|never 1\d)\b[\s\S]{0,160}\b(she|girl|accuser)\b", re.I)
INITIALS = re.compile(r"\b(?!US|UK|EU|UN|NY|DC|PR|TV|AG|DA|GP|PB|DT|JE)[A-Z]{2}[’']s\b|\b[A-Z]\.\s?[A-Z]\.(?!\s?[A-Z])")
fold = lambda s: "".join(c for c in unicodedata.normalize("NFKD", s.replace("ø", "o").replace("Ø", "O")) if not unicodedata.combining(c))
W = r"[A-Za-z][A-Za-z'’\-]*"


def load_names(d):
    F = set(n.strip().lower() for n in fold(open(d + "/first.txt", encoding="utf8", errors="ignore").read()).split("\n"))
    F |= {r["name"].lower() for r in csv.DictReader(open(d + "/ssa.csv"))}
    z = zipfile.ZipFile(d + "/nltk.zip"); F |= {n.strip().lower() for f in ("names/male.txt", "names/female.txt") for n in z.read(f).decode("latin1").split("\n")}
    L = set(n.strip().lower() for n in fold(open(d + "/last.txt", encoding="utf8", errors="ignore").read()).split("\n"))
    global CORE, DICT
    CORE = {r["name"].lower() for r in csv.DictReader(open(d + "/ssa.csv"))} | {n.strip().lower() for f in ("names/male.txt", "names/female.txt") for n in z.read(f).decode("latin1").split("\n")}
    DICT = {w.strip() for w in open(d + "/words.txt", encoding="utf8", errors="ignore") if w[:1].islower()}
    return {n for n in F if len(n) > 1}, {n for n in L if len(n) > 2}


# first names that are also words or places, so counting how often they are written small does not catch them
ANY = set("anna ana amy heather marina jenn jenns karyna karina jane kyle corina annie alexia mila tara hanna lora deb ava svetlana nadia lana sarah consuelo jacques yves dimitri hossain carlyn ada rene neale edmond bebe yfke tatiana natasha natalia olga irina julia ekaterina anastasia anastasiya kira lola nina elena alina daria maria marie sophie celina celine".split())
CAPS = set("sue angel joy melody crystal candy penny daisy violet dawn flora iris alma sierra scarlet destiny savanna jewel velvet cherry willow bonny dee drew hunter ivory star amber ruby pearl rose lily holly ginger brandy sherry misty robin carol grace faith charity hope eve sky summer autumn april june may".split()) - set("star hope charity eve sky summer autumn april june may grace faith rose".split())


class Mask:
    def __init__(s, texts, F, L):
        low, up = collections.Counter(), collections.Counter()
        for t in texts:
            for m in re.finditer(W, t):
                w = m[0]; (low if w[0].islower() else up)[w.lower()] += 1
        s.low, s.up, s.F, s.L = low, up, F, L; s.k = max(1, len(texts) / 16000)
        pub = [r.split("|")[0] for r in PEOPLE.strip().split("\n")] + [n.strip() for n in MENTIONED.replace("\n", " ").split(";") if n.strip()]
        s.full = {tuple(re.findall(W, fold(n).lower())) for n in pub}; s.full |= {(a[0], a[-1]) for a in s.full if len(a) > 1}
        extra = {tuple(re.findall(W, fold(r.split('|')[0]).lower())) for r in MORE_PEOPLE.split('\n')}
        # a surname on its own is fine when only a public person is likely meant; short or everyday ones are not
        s.sur = {a[-1] for a in s.full if len(a) > 1 and len(a[-1]) > 3 and a[-1] not in ("brown", "black", "stone", "miller", "jones", "johnson", "harris", "church", "allen", "king", "cohen", "stern", "robert", "page", "ward", "rose", "cook", "rice", "stewart", "watson", "jackson", "thomas", "farkas", "roberts", "boyden", "maxwell", *("mitchell morris barrett hanson hill rubin bishop baron lloyd klein pierce marsh beck lang mitchell collardi wolfe hauser".split()))} | {"maxwell"}
        s.full |= extra | {(a[0], a[-1]) for a in extra if len(a) > 1}      # after the surnames: these only show in full
        s.one = {"donald", "barack", "hillary", "vladimir", "ghislaine", "jeffrey", "jeff", "bibi", "ivanka", "jared", "melania", "potus"}
        s.place = set(PLACES)

    def common(s, w):  # an ordinary word: written small far more often than with a capital
        return s.low[w] > 12 and s.low[w] > 1.5 * s.up[w]

    def __call__(s, t, own=()):
        own = {fold(x).lower() for x in own}; hid = 0
        t = re.sub(r"https?://\S+|www\.\S+", lambda m: "[link: " + re.sub(r"^https?://(www\.)?|^www\.|/.*", "", m[0])[:40] + "]", t)
        t = re.sub(r"\S+@\S+", "[email]", t); t = re.sub(r"\+?\(?\d[\d\s().\-]{7,}\d", "[number]", t)
        t = re.sub(r"\b\d{1,5}\s+(?:[NSEW]\.?\s+|East |West |North |South )?[A-Z0-9][\w.]*(?:\s+[A-Z][\w.]*){0,2}\s+(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Way|Drive|Dr|Lane|Ln|Place|Pl|Court|Ct)\b\.?", "[address]", t)
        T = [(m.start(), m.end(), m[0], fold(m[0]).lower().replace("’", "'")) for m in re.finditer(W, t)]; n = len(T); act = [0] * n; i = 0
        gap = lambda a, b: re.fullmatch(r"\.?\s{1,2}(?:[A-Za-z]\.\s{1,2})?", t[T[a][1]:T[b][0]]) is not None
        base = lambda w: re.sub(r"'s?$", "", w)
        while i < n:                                                    # public names first
            for k in (4, 3, 2):
                if i + k <= n and tuple(base(x[3]) for x in T[i:i + k]) in s.full and all(gap(j, j + 1) for j in range(i, i + k - 1)):
                    for j in range(i, i + k): act[j] = 1
                    i += k; break
            else: i += 1
        for i, (a, b, w, l) in enumerate(T):
            if act[i] or t[a - 1:a] in ("[", ":") and "[link" in t[max(0, a - 60):a]: continue
            l = base(l); cap = w[0].isupper()
            if l in ("email", "number", "address", "link", "name"): continue
            nxt = T[i + 1] if i + 1 < n and gap(i, i + 1) else None; prev = T[i - 1] if i and gap(i - 1, i) else None
            if s.k > 1 and l not in own and (l in ANY or cap and l in CAPS): act[i] = 2; continue
            title = prev and prev[3] in ("mr", "mrs", "ms", "miss", "dr", "prof", "sir", "lady", "judge", "detective", "agent", "aunt", "uncle", "cousin", "baby")
            if l in own or l in s.sur and cap and not (prev and prev[2][0].isupper() and base(prev[3]) in s.F and not act[i - 1]) and not (nxt and nxt[2][0].isupper() and base(nxt[3]) in s.L and not s.common(base(nxt[3]))): act[i] = 1; continue
            if l in s.one and not (nxt and nxt[2][0].isupper() and not s.common(base(nxt[3])) and base(nxt[3]) not in s.sur): act[i] = 1; continue
            if title and cap and not s.common(l): act[i] = 2; continue
            first, last = l in s.F, l in s.L
            if cap and first and not s.common(l) and l not in s.place: act[i] = 2; continue
            if not cap and l not in s.place and len(l) > 2 and (l in CORE and (l not in DICT or s.low[l] <= 5 * s.k and s.up[l] > 0 and s.low[l] < s.up[l] * 3) or first and l not in DICT and s.up[l] > s.low[l] * (.6 if s.k == 1 else .1)) and not s.low[l] > max(25, 4 * s.up[l]): act[i] = 2; continue
            if re.fullmatch(r"virgin+i?a", l) and not (prev and prev[3] == "west"): act[i] = 2; continue
            if cap and last and prev and act[i - 1] == 2 and not s.common(l): act[i] = 2; continue
            if cap and first and nxt and nxt[2][0].isupper() and base(nxt[3]) in s.L and not s.common(base(nxt[3])) and l not in s.place: act[i] = 2; act[i + 1] = act[i + 1] or 2; continue
            if cap and last and not first and not s.common(l) and l not in s.place and s.low[l] <= .02 * s.up[l] and s.up[l] < 25 * s.k: act[i] = 2   # a rare surname alone
        for i in range(n):                                              # the word after a hidden first name is its surname
            if act[i] == 2 and i + 1 < n and not act[i + 1] and gap(i, i + 1) and T[i + 1][2][0].isupper() and not s.common(base(T[i + 1][3])) and T[i + 1][3] not in s.place: act[i + 1] = 2
        out, p = [], 0
        for i, (a, b, w, l) in enumerate(T):
            if act[i] != 2: continue
            out.append(t[p:a]); out.append("[name]"); p = b; hid += 1
        out.append(t[p:]); return re.sub(r"\[name\](?:[\s.]{1,3}(?:[A-Z]\.\s)?\[name\])+", "[name]", "".join(out)), hid


HEAD = re.compile(r"(?m)^[>\s]*(?:From|Von|De)\s*:[ \t]*(?P<f>[^\n]{0,140})|(?:\bOn\b|\bAm\b|\bLe\b|\d{4})[^\n]{0,90}(?:\n[>\s]*[^\n]{0,70})?\bwrote\b\s*:?")
JE = re.compile(r"je+[vy]?.?acation|epstein|jeff(?:rey)?\b|\bjee\b", re.I)
letters = lambda s: re.sub(r"[^a-z0-9]", "", fold(s).lower())


class Scan:
    """One document: who its own headers say wrote each stretch of text."""
    def __init__(s, t):
        s.t = t = fold(t); s.at = []; o = []
        for i, c in enumerate(t):
            if c.isalnum(): o.append(c.lower()); s.at.append(i)
        s.flat = "".join(o); s.h = []
        for m in HEAD.finditer(t):
            block = t[m.start():m.end() + 420] if m["f"] is not None else ""; to = re.search(r"(?m)^[>\s]*(?:To|Tt|An)\s*:?[ \t]+([^\n]*(?:\n(?![>\s]*(?:Subject|Cc|CC|Sent|Date|From|Re)\b)[^\n]{0,80})?)", block)
            s.h.append((m.start(), m.end(), m["f"] if m["f"] is not None else m[0], to[1] if to else ""))

    def owner(s, body):
        b = letters(body); found = None
        for k in (0, 25, 60, 120):
            q = b[k:k + 26]
            if len(q) < min(26, len(b)) or len(q) < 4 and len(b) > 4: break
            j = s.flat.find(q)
            if j >= 0:
                if len(q) < 12 and s.flat.count(q) > 1: return None      # too short to be sure which one it is
                found = s.at[j]; break
        if found is None: return None
        k = max((i for i, h in enumerate(s.h) if h[1] <= found + 2), default=None)
        return k


def is_name(n, alts, text):
    x = letters(re.sub(r"\bwrote\b.*", "", text, flags=re.S)); parts = [letters(w) for w in n.split()]
    if n == "JE": return bool(JE.search(text)) or bool(re.search(r"(?:^|[\s,\"'])[jJ]\s*(?:<|\[|$|wrote)", text))
    return len(parts[-1]) > 3 and parts[-1] in x and (parts[0] in x or len(parts) == 1) or any(len(letters(a)) > 4 and letters(a) in x for a in alts) or "LHS" in text and n == "Larry Summers" or "GMAX" in text.upper() and n == "Ghislaine Maxwell"


def thin(l):
    out = []
    for m in l:
        w = set(re.findall(r"\w+", m[4].lower()))
        for o in out[-14:]:
            if o[1] == m[1] and o[2] == m[2] and o[0][:10] == m[0][:10] and w and not m[6] & 1:
                v = set(re.findall(r"\w+", o[4].lower()))
                if v and len(w & v) / max(1, min(len(w), len(v))) > .85 and min(len(w), len(v)) > 3:
                    if len(m[4]) > len(o[4]): o[3:] = m[3:]
                    break
        else: out.append(m)
    return out


def main(src, raw, names, dst):
    key = lambda x: re.sub(r"\s+", " ", re.sub(r"\s*[\[<(].*", "", fold(str(x or ""))).strip(" \"'")).lower() or fold(str(x or "")).strip(" <>[]\"'").lower()
    csv.field_size_limit(10 ** 9); RAW = {r["filename"]: r["text"] for r in csv.DictReader(open(raw, encoding="utf8", errors="replace"))}; scans = {}; alts = {"JE": []}
    who, info = {}, {}
    for r in PEOPLE.strip().split("\n"):
        n, role, alt = (r.split("|", 2) + [""])[:3]; info[n] = role; alts[n] = [n] + [a.strip() for a in alt.split(";") if a.strip()]
        for a in [n] + alt.split(";"):
            if a.strip(): who[fold(a.strip()).lower()] = n
    for a in EPSTEIN.split(";"): who[a] = "JE"
    rows = pq.read_table(src).to_pylist(); TH = [(r["source_file"], r["subject"] or "", json.loads(r["messages"])) for r in rows]; F, L = load_names(names)
    mask = Mask([str(q.get("body") or "") + " " + str(q.get("subject") or "") for _, _, m in TH for q in m], F, L); seen = {}; C = collections.defaultdict(list); st = collections.Counter()
    for f, sub, ms in TH:
        doc = (re.search(r"HOUSE_OVERSIGHT_(\d+)", f) or [None, ""])[1]
        inside = {who.get(key(x)) for q in ms for x in [q.get("sender")] + list(q.get("recipients") or [])} - {None, "JE"}
        for q in ms:
            st["read"] += 1; b = re.sub(r"[ \t]+", " ", str(q.get("body") or "")).strip()
            if not b: continue
            s = who.get(key(q.get("sender"))); guess = 0
            if s is None: st["sender not shown"] += 1; continue
            sc = scans.get(f) or scans.setdefault(f, Scan(RAW.get(f, ""))); h = sc.owner(b)
            if h is None: st["not found in the scan"] += 1; continue
            if not is_name(s, alts[s], sc.h[h][2]): st["scan does not name that sender"] += 1; continue
            near = [sc.h[j][2] for j in (h - 1, h + 1) if 0 <= j < len(sc.h)]; cand = [n for n in inside | {who.get(key(x)) for x in (q.get("recipients") or [])} if n and n not in ("JE", s)]
            if s == "JE":
                other = {n for n in cand if is_name(n, alts[n], sc.h[h][3])} or {n for n in cand if any(is_name(n, alts[n], x) for x in near)}
                if not other: st["scan does not show who Epstein wrote to"] += 1; continue
            else:
                if not (JE.search(sc.h[h][3]) or any(is_name("JE", [], x) for x in near)): st["scan does not show Epstein in it"] += 1; continue
                other = {s}
            try: d = when.parse(re.sub(r"\(.*?\)|(?<=\d)(st|nd|rd|th)\b", "", str(q.get("timestamp") or "")), fuzzy=True, ignoretz=True); d = d if 2002 <= d.year <= 2019 else None
            except Exception: d = None
            h = hashlib.md5((s + ",".join(sorted(other)) + re.sub(r"\W+", "", b.lower())[:160]).encode()).hexdigest() + (d.strftime("%Y%m%d") if d else "")
            if h in seen: continue
            seen[h] = 1; own = {x for n in other | {s} if n != "JE" for x in re.findall(W, n)} | {"jeffrey", "epstein"}; risky = bool(RISK.search(b) or RISK.search(str(q.get("subject") or ""))); full = len(b)
            t, k = mask(b, own); subj, ks = mask(re.sub(r"^((re|fw|fwd)\s*:\s*)+", "", str(q.get("subject") or sub), flags=re.I), own); held = bool(risky and (k or ks or INITIALS.search(b)) or RISK.search(b) and SMEAR.search(b))
            if held: t = ""; subj = ""; st["held"] += 1
            elif len(t) > CUT: t = t[:CUT].rsplit(" ", 1)[0]; st["cut"] += 1
            st["hidden"] += 0 if held else k; st["shown"] += not held
            for n in other: C[n].append([d.strftime("%Y-%m-%dT%H:%M") if d else "", 1 if s == "JE" else 0, "" if s in ("JE", n) else s, subj[:140], t, doc, (1 if held else 0) | (2 if guess else 0), full if len(t) < full and full > CUT and not held else 0])
    os.makedirs(dst + "/c", exist_ok=True); P = []
    for n, l in C.items():
        if sum(1 for m in l if not m[6] & 1) < 2: continue
        l.sort(key=lambda m: (m[0] == "", m[0])); l = C[n] = thin(l); slug = re.sub(r"[^a-z]+", "-", fold(n).lower()).strip("-"); y = collections.Counter(m[0][:4] for m in l if m[0]); json.dump(l, open(f"{dst}/c/{slug}.json", "w"), ensure_ascii=False, separators=(",", ":"))
        P.append([n, slug, info[n], len(l), sum(1 for m in l if m[1]), sum(1 for m in l if m[6] & 1), l[0][0][:10], max(m[0] for m in l)[:10], [y.get(str(q), 0) for q in range(2006, 2020)]])
    P.sort(key=lambda p: -p[3]); json.dump({"people": P, "stats": st}, open(dst + "/people.json", "w"), ensure_ascii=False, separators=(",", ":")); return P, st, mask


if __name__ == "__main__":
    P, st, _ = main(*sys.argv[1:5]); print(dict(st)); [print(p[:8]) for p in P]
