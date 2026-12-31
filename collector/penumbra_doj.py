"""Reads the emails out of the Justice Department's Epstein release (Data Sets 8 to 12, January 2026), from the public text copy at huggingface.co/datasets/kabasshouse/epstein-data.

python penumbra_doj.py DOCS_DIR OUT.pkl

Who sent what comes only from the From, To and "wrote:" lines in the document itself. Nothing is guessed."""
import glob, hashlib, multiprocessing as mp, pickle, re, sys, collections
LAB = r"From|To|Cc|CC|Bcc|BCC|Sent|Date|Subject|Subj|Importance|Attachments?|Reply-To"
LINE = re.compile(rf"^[> \t*|]*({LAB})[ \t*]*:\**[ \t]*(.*)$", re.I)
WROTE = re.compile(r"\b(?:wr[o=][t=]e?=?|schrieb|a écrit)\s*[:=]+", re.I)
OPEN = re.compile(r"(?:^|(?<=[\s>:]))(?:On|O=|=n|Am|Le|Den|El|Il)\s+(?=(?:=|\w)\w{1,9}\.?,?\s+(?:\w|=)|\d{1,2}[ ./]|\d{4}-)", re.I)


def quotes(t):
    """Each "On <date>, <name> wrote:". The opening is looked for backwards and never past another "wrote:"."""
    end = 0
    for m in WROTE.finditer(t):
        lo = max(end, m.start() - 420); o = None
        for q in OPEN.finditer(t, lo, m.start()):
            if DATE.search(t[q.end():q.end() + 24]): o = q
        yield (o.start() if o else m.start(), m.end(), re.sub(r"[>\s]+", " ", re.sub(r"<[^>\n]*>|[<>]", " ", t[o.start():m.end()])) if o else None); end = m.end()


JE = re.compile(r"je+[vy]?.?acation|jeffrey\s*(?:e\b|e\.|=|epstein)|jeff\s+epstein|epstein,?\s*jeff|jeeproject|jeffreyepstein|\bjep\b|^\W*j\W*$|^\W*jee?\W*$|^\W*jeffrey\W*(?:<.*)?$", re.I)
OFFICE = (("Lesley Groff", re.compile(r"\bgroff\b|lesley\s*g\b", re.I)), ("Ghislaine Maxwell", re.compile(r"\bg\.?\s?max(?:well)?\b|gmax|ghislaine", re.I)))      # people wrote to his assistant and to Maxwell too
FOOT = re.compile(r"the\s{1,3}information\s{1,3}contained\s{1,3}in\s{1,3}this\s{1,3}communication\s{1,3}is", re.I)
ENDF = re.compile(r"all\s{1,3}rights\s{1,3}reserved|including\s{1,3}all\s{1,3}attachments\.?", re.I)
PLIST = re.compile(r"<\?xml|<!DOCTYPE plist", re.I)
JUNK = re.compile(r"(?m)^[ \t]*(?:EFTA[_\w]*\d+|(?:-+ *)?Page \d+( of \d+)?(?: *-+)?|Sent (?:from|via) my .*|--+|\*{4,}|_{4,}|\[?image:?.*|[*=\-_ ]{8,}|<image\d.*|Get Outlook for .*|Sent from .{3,30})[ \t]*$|=$|<mailto:[^>]*>|\[mailto:[^\]]*\]")
DATE = re.compile(r"\b(?:mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{1,2}[/.]\d{1,2}[/.]\d{2,4}|\d{4}-\d\d)", re.I)


def heads(L):
    """Header blocks: (first line, line after, {label: value})."""
    out, i, n = [], 0, len(L)
    while i < n:
        m = LINE.match(L[i])
        if not m or m[1].lower() not in ("from", "to", "sent", "date", "subject"): i += 1; continue
        a, h, order, blank, last = i, {}, [], 0, None
        while i < n and i - a < 40:
            m = LINE.match(L[i])
            if m:
                k = m[1].lower()
                if k == "from" and "from" in h: break
                if k not in h: h[k] = m[2].strip(); order.append(k); last = k
                i += 1; blank = 0
            elif not L[i].strip():
                blank += 1; i += 1
                if blank > 1 or {"from", "to"} <= set(h) and ("date" in h or "sent" in h) and all(h.get(k) for k in ("from",)): break
            elif last in ("to", "cc") and h[last] and re.search(r"[;,<@]\s*$|^\s*[\w.\"'].{0,60}(?:<|;|@)", L[i - 1] + "\n" + L[i]) and len(L[i]) < 140 and not re.search(r"[.!?]\s*$", L[i]): h[last] += " " + L[i].strip(); i += 1
            else: break
        if "from" in h and not h["from"]:                               # all the labels first, then all the values
            empty = [k for k in order if not h[k]]; vals = []; j = i
            while j < n and len(vals) < len(empty) and j - i < 14:
                if L[j].strip(): vals.append(L[j].strip())
                j += 1
            d = [q for q, k in enumerate(empty) if k in ("sent", "date")]
            if len(empty) >= 3 and d and len(vals) > d[0] and DATE.search(vals[d[0]]) and len(vals[0]) < 80:
                for k, v in zip(empty, vals): h[k] = v
                if "to" in empty and (re.match(r"\W*(?:re|fw|fwd)\b", h["to"], re.I) or re.search(r"['’]s\b|[?!]", h["to"]) or not re.search(r"[A-Za-z]{2}", h["to"]) or len(h["to"]) > 60 and not re.search(r"[;<@\[]", h["to"])): h["from"] = ""      # a blacked-out To line shifts everything up
                i = j
        if "from" in h and ("to" in h or "sent" in h or "date" in h): out.append((a, i, h))
        elif i == a: i += 1
    return out


def split(t):
    t = re.sub(r"\n[ \t]*(?:\n[ \t]*){2,}", "\n\n", re.sub(r"[ \t]{2,}", " ", t.replace("\r", ""))); out, at = [], 0
    for m in FOOT.finditer(t):                                          # his legal footer, on every email
        if m.start() < at: continue
        e = None
        for e in ENDF.finditer(t, m.end(), m.end() + 1100): pass
        out.append(t[at:m.start()]); at = e.end() if e else min(len(t), m.end())
    t = "".join(out) + t[at:]; out, at = [], 0
    for m in PLIST.finditer(t):                                         # what the Mail app stored after the message
        if m.start() < at: continue
        e = t.find("</plist>", m.end()); out.append(t[at:m.start()]); at = e + 8 if e > 0 else min(len(t), m.end() + 1500)
    t = "".join(out) + t[at:]; t = JUNK.sub("", t); t = re.sub(r"=\n", "", t)
    marks = []; at = 0; pos = []; L = t.split("\n")
    for l in L: pos.append(at); at += len(l) + 1
    pos.append(at)
    for a, b, h in heads(L): marks.append((pos[a], pos[min(b, len(L))], "h", h))
    for x, y, q in quotes(t):
        if not any(a <= x < b for a, b, _, _ in marks): marks.append((x, y, "w", q))
    marks.sort(key=lambda m: m[0]); out = []; up = None
    for i, (a, b, k, h) in enumerate(marks):
        body = re.sub(r"(?m)^[> \t]*>", "", t[b:marks[i + 1][0] if i + 1 < len(marks) else len(t)]); body = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", body)).strip()
        if k == "h": s, to, d, sub = h.get("from", ""), (h.get("to", "") + " ; " + h.get("cc", "")).strip(" ;"), h.get("sent") or h.get("date") or "", h.get("subject", "")
        else:
            m = h and re.match(r"\s*\S+\s+(.*?\d{1,2}[:.h]\d\d(?::\d\d)?(?:\s*[AP]\.?M\.?)?(?:\s*\(?(?:GMT|UTC|EST|EDT|[A-Z]{3,4})?[+-]?[\d:]*\)?)?|.*?\b(?:19|20)\d\d)\W+(?:at\s+\S+\s+)?(.*?)\W*(?:wr[o=][t=]e?=?|schrieb|a écrit)\s*[:=]+$", h, re.S | re.I)
            if not m: up = None; continue
            d, s, to, sub = m[1], m[2], up or "", out[-1][3] if out else ""
        out.append((s.strip(), to, d, sub, body, k)); up = s.strip() or None
    return out


def work(f):
    import pyarrow.parquet as pq
    out, st = {}, collections.Counter()
    for b in pq.ParquetFile(f).iter_batches(10000, columns=["file_key", "dataset", "full_text"]):
        for k, d, t in zip(*[c.to_pylist() for c in b.columns]):
            if not t or not k.startswith("EFTA") or len(t) > 400000 or not re.search(r"(?im)^[> \t*|]*from[ \t*]*:|\bwrote\s*:", t): continue
            st["docs"] += 1
            for s, to, dt, sub, body, kind in split(t):
                st["messages"] += 1; a, z = bool(JE.search(s)), bool(JE.search(to))
                via = ""
                if not a and not z:
                    for w, r in OFFICE:
                        x, y = bool(r.search(s)), bool(r.search(to))
                        if x != y: a, z, via = x, y, w; break
                if a == z or not body or not re.search(r"[A-Za-z]{2}", body) or (a and len(to) < 3) or (z and len(s) < 3): continue
                o = to if a else s; q = hashlib.md5((via + ("1" if a else "0") + re.sub(r"\W", "", o.lower())[:12] + re.sub(r"\W", "", body.lower())[:180]).encode()).digest()
                v = (int(a), o[:600], dt[:80], sub[:200], body[:6000], k, kind, len(body), via)
                if q not in out or (kind == "h") > (out[q][6] == "h"): out[q] = v
    st["kept"] = len(out); print(f.split("/")[-1], dict(st), flush=True); return out


if __name__ == "__main__":
    fs = sorted(glob.glob(sys.argv[1] + "/documents-0*.parquet")); allm = {}
    with mp.Pool(2) as p:
        for r in p.imap_unordered(work, fs):
            for k, v in r.items():
                if k not in allm or (v[6] == "h") > (allm[k][6] == "h"): allm[k] = v
    print(len(allm), "messages to or from Epstein"); pickle.dump(list(allm.values()), open(sys.argv[2], "wb"), 4)
