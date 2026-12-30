"""Exact upload days for Colloquy's episodes. YouTube's channel lists only say "1 year ago", which is useless
for working out who said something first, so this asks for each video's own date, a few bytes at a time.
Run: python collector/dates.py DATES.json.gz MINUTES     Keeps what it has, newest episodes first, and stops early if refused."""
import concurrent.futures as cf, datetime as dt, gzip, http.client, json, ssl, sys, threading, time
from pathlib import Path
G = Path(__file__).resolve().parent.parent / "graph/data"; F = Path(sys.argv[1]); END = time.time() + float(sys.argv[2]) * 60; WORK = int(sys.argv[3]) if len(sys.argv) > 3 else 12
HAVE = json.loads(gzip.decompress(F.read_bytes())) if F.exists() else {}
want = {}
for f in G.glob("p/*.json"):
    for o in json.loads(f.read_text()).values():
        if isinstance(o, dict):
            for x in o.get("v", []): want[x[0]] = x[3]
todo = sorted((k for k in want if k not in HAVE and len(k) == 11), key=lambda k: -(want[k] or 0)); L = threading.local(); bad = 0; print(len(want), "videos,", len(HAVE), "dated,", len(todo), "to do", flush=True)
FIELDS = "contents.twoColumnWatchNextResults.results.results.contents.videoPrimaryInfoRenderer.dateText"
def ask(v):
    global bad
    if time.time() > END or bad > 60: return None
    body = json.dumps({"context": {"client": {"clientName": "WEB", "clientVersion": "2.20261201.00.00", "hl": "en"}}, "videoId": v})
    for t in range(2):
        try:
            if not getattr(L, "c", None):
                import os, urllib.parse
                p = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
                if p: u = urllib.parse.urlparse(p); L.c = http.client.HTTPSConnection(u.hostname, u.port, timeout=25, context=ssl.create_default_context()); L.c = tunnel(u)
                else: L.c = http.client.HTTPSConnection("www.youtube.com", timeout=25)
            L.c.request("POST", "/youtubei/v1/next?prettyPrint=false&fields=" + FIELDS, body, {"content-type": "application/json", "user-agent": "Mozilla/5.0"}); r = L.c.getresponse(); b = r.read()
            if r.status != 200: bad += 1; time.sleep(2); return None
            i = b.find(b'"simpleText"'); s = b[i:].split(b'"')[3].decode() if i > 0 else ""
            for p in ("Premiered ", "Streamed live on ", "Started streaming on ", "Streamed live "): s = s.replace(p, "")
            try: d = (dt.datetime.strptime(s, "%b %d, %Y").date() - dt.date(1970, 1, 1)).days
            except ValueError: d = 0
            bad = max(0, bad - 1); return v, d, len(b)
        except Exception as e: L.c = None; err = e
    bad += 1; return None
def tunnel(u):
    import http.client as h
    c = h.HTTPSConnection(u.hostname, u.port, timeout=25) if u.scheme == "https" else h.HTTPConnection(u.hostname, u.port, timeout=25)
    c = h.HTTPSConnection(u.hostname, u.port, timeout=25, context=ssl.create_default_context()) if u.scheme == "http" else c; c.set_tunnel("www.youtube.com", 443); return c
def save(): F.write_bytes(gzip.compress(json.dumps(HAVE, separators=(",", ":")).encode(), 9))
t0 = t1 = time.time(); n = size = 0
with cf.ThreadPoolExecutor(WORK) as x:
    for b in range(0, len(todo), 600):
        for r in x.map(ask, todo[b:b + 600]):
            if r: HAVE[r[0]] = r[1]; n += 1; size += r[2]
        if time.time() - t1 > 45: save(); t1 = time.time(); print(n, round(n / (time.time() - t0), 1), "a second", bad, flush=True)
        if time.time() > END or bad > 60: break
save(); print("got", n, "dates at", round(n / max(1, time.time() - t0), 1), "a second,", round(size / max(1, n)), "bytes each,", sum(1 for v in HAVE.values() if v == 0), "without a date,", "refused" if bad > 60 else "fine")
